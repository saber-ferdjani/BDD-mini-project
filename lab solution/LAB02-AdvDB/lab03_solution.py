import operator
import re
import struct

from heap_file import create_heap_file
from lab02_solution import (load_schema, get_table, parse_type,
                            insert_structured_record, read_all_structured_records)

# Comparison operators allowed in WHERE, and the Python function that applies each one
OPERATORS = {
    '=': operator.eq, '!=': operator.ne, '<>': operator.ne,
    '<': operator.lt, '>': operator.gt, '<=': operator.le, '>=': operator.ge,
}

SELECT_RE = re.compile(
    r"SELECT\s+(?P<fields>.+?)\s+FROM\s+(?P<table>\w+)"
    r"(?:\s+WHERE\s+(?P<where>.+?))?\s*;?\s*$",
    re.IGNORECASE | re.DOTALL)

INSERT_RE = re.compile(
    r"INSERT\s+INTO\s+(?P<table>\w+)\s*\((?P<fields>[^)]*)\)"
    r"\s*VALUES\s*\((?P<values>.*)\)\s*;?\s*$",
    re.IGNORECASE | re.DOTALL)

# One token of a WHERE clause or of a VALUES list, after optional spaces:
TOKEN_RE = re.compile(r"""\s*(
      '(?:[^']|'')*'
    | "(?:[^"]|"")*"
    | <=|>=|!=|<>|[=<>,]
    | [^\s,=<>!'"]+
)""", re.VERBOSE)


# Helpers

def get_field_type(table, field_name):
    """Type of field_name in the table description, e.g. 'char(20)'."""
    for field in table['fields']:
        if field['name'] == field_name:
            return field['type']
    raise ValueError(f"Unknown field '{field_name}' in table '{table['table_name']}'.")


def tokenize(text):
    """Split a WHERE clause or a VALUES list into tokens.
    "name = 'O''Brien' AND id > 3"  ->  ['name', '=', "'O''Brien'", 'AND', 'id', '>', '3']
    Anything that is not a token, such as a quote that is never closed, is an error."""
    tokens, pos, text = [], 0, text.rstrip()
    while pos < len(text):
        m = TOKEN_RE.match(text, pos)
        if not m:
            raise ValueError(f"Unclosed quote or unexpected character at: {text[pos:].strip()}")
        tokens.append(m.group(1))
        pos = m.end()
    return tokens


def split_values(text):
    """"4, 'Alice', 4500"  ->  ['4', "'Alice'", '4500']   (exactly one comma between two values)"""
    tokens = tokenize(text)
    values, commas = tokens[0::2], tokens[1::2]
    if len(tokens) % 2 == 0 or ',' in values or any(c != ',' for c in commas):
        raise ValueError(f"Invalid VALUES list: ({text}).")
    return values


def convert_value(token, field_type):
    """Turn a literal written in the query into a Python value of the field's type:
    '3' -> 3 (int),   '4500' -> 4500.0 (float),   "'O''Brien'" -> "O'Brien" (char / varchar).
    Text values must be written between quotes."""
    quoted = token[0] in "'\""
    if quoted:
        quote = token[0]
        token = token[1:-1].replace(quote * 2, quote)   # remove the quotes, '' -> '

    base, _ = parse_type(field_type)
    if base in ('char', 'varchar'):
        if not quoted:
            raise ValueError(f"Text value {token} must be written between quotes: '{token}'.")
        return token
    try:
        if base == 'int':
            return int(token)
        if base == 'float':
            # Round to a 4-byte float, the precision used in the file,
            # so that "WHERE salary = 3200.1" still finds the stored value.
            return struct.unpack('>f', struct.pack('>f', float(token)))[0]
    except (ValueError, OverflowError):
        raise ValueError(f"'{token}' is not a valid {field_type} value.") from None
    raise ValueError(f"Unknown type '{field_type}'.")


def parse_where(where, table):
    """Parse the text after WHERE.
    'id = 3'                   -> {'field': 'id', 'value': 3}
    'salary > 3000 AND id < 4' -> {'and': [{'field': 'salary', 'op': '>', 'value': 3000.0},
                                           {'field': 'id', 'op': '<', 'value': 4}]}
    'op' is written only when the operator is not '=', so the basic case
    looks exactly like the README example."""
    tokens = tokenize(where)
    conditions = []
    i = 0
    while True:
        # each condition is 3 tokens: field, operator, value
        if len(tokens) < i + 3 or tokens[i + 1] not in OPERATORS:
            raise ValueError(f"Invalid WHERE condition: '{where}'.")
        field, op, value = tokens[i:i + 3]
        condition = {'field': field}
        if op != '=':
            condition['op'] = op
        condition['value'] = convert_value(value, get_field_type(table, field))
        conditions.append(condition)

        i += 3
        if i == len(tokens):                     # no more conditions
            break
        if tokens[i].upper() != 'AND':
            raise ValueError(f"Only AND is supported between conditions, got '{tokens[i]}'.")
        i += 1

    return conditions[0] if len(conditions) == 1 else {'and': conditions}


def matches(record, condition):
    """True if the decoded record satisfies the parsed condition (None = no WHERE)."""
    if condition is None:
        return True
    if 'and' in condition:
        return all(matches(record, c) for c in condition['and'])
    compare = OPERATORS[condition.get('op', '=')]
    return compare(record[condition['field']], condition['value'])


# 1. Parse SELECT queries

def parse_select_query(query, schema) -> dict:
    """Parse a simple SELECT query into a structured dictionary.
    Example output:
    {
        "fields": ["name", "salary"],
        "table": "Employee",
        "condition": {"field": "id", "value": 3}
    }
    'SELECT *' gives the list of all the fields of the table.
    Without WHERE, condition is None."""
    m = SELECT_RE.match(query.strip())
    if not m:
        raise ValueError(f"Invalid SELECT query: '{query}'.")

    table = get_table(m['table'], schema)
    all_fields = [field['name'] for field in table['fields']]

    if m['fields'].strip() == '*':
        fields = all_fields
    else:
        fields = [name.strip() for name in m['fields'].split(',')]
        unknown = [name for name in fields if name not in all_fields]
        if unknown:
            raise ValueError(f"Unknown field(s) {unknown} in table '{table['table_name']}'.")

    condition = parse_where(m['where'], table) if m['where'] else None
    return {'fields': fields, 'table': table['table_name'], 'condition': condition}


# 2. Parse INSERT queries

def parse_insert_query(query, schema) -> dict:
    """Parse a simple INSERT query into a structured dictionary.
    Example output:
    {
        "table": "Employee",
        "fields": ["id", "name", "salary"],
        "values": [4, "Alice", 4500.0]
    }
    Each value is converted to the type of its field (salary is a float, so 4500 -> 4500.0)."""
    m = INSERT_RE.match(query.strip())
    if not m:
        raise ValueError(f"Invalid INSERT query: '{query}'.")

    table = get_table(m['table'], schema)
    fields = [name.strip() for name in m['fields'].split(',')]
    tokens = split_values(m['values'])
    if len(tokens) != len(fields):
        raise ValueError(f"{len(fields)} fields but {len(tokens)} values.")

    values = [convert_value(token, get_field_type(table, name))
              for name, token in zip(fields, tokens)]
    return {'table': table['table_name'], 'fields': fields, 'values': values}


# 3. Execute queries

def execute_query(query, schema):
    """Execute a SELECT or INSERT query on the structured records stored in the heap file.
    SELECT -> list of result rows (dictionaries with only the selected fields).
    INSERT -> (page_number, record_id) where the new record was stored."""
    words = query.split()
    command = words[0].upper() if words else ''

    if command == 'SELECT':
        q = parse_select_query(query, schema)
        return [{name: record[name] for name in q['fields']}
                for record in read_all_structured_records(q['table'], schema)
                if matches(record, q['condition'])]

    if command == 'INSERT':
        q = parse_insert_query(query, schema)
        record = dict(zip(q['fields'], q['values']))
        return insert_structured_record(q['table'], schema, record)

    raise ValueError("Only SELECT and INSERT queries are supported.")


# Demo

if __name__ == '__main__':
    schema = load_schema()

    # start with empty table files
    for table in schema:
        create_heap_file(table['file_name'])

    queries = [
        "INSERT INTO Employee (id, name, salary) VALUES (1, 'Bob', 3200.5);",
        "INSERT INTO Employee (id, name, salary) VALUES (2, 'Charlie', 5100.25);",
        "INSERT INTO Employee (id, name, salary) VALUES (3, 'Dana', 2800);",
        "INSERT INTO Employee (id, name, salary) VALUES (4, 'Alice', 4500);",
        "INSERT INTO Dept (id, name, Location) VALUES (10, 'Research', 'Building A');",
        "INSERT INTO Dept (id, Location, name) VALUES (20, 'Building B, 2nd floor', 'Sales');",
        "SELECT * FROM Employee;",
        "SELECT name, salary FROM Employee WHERE id = 3;",
        # optional part: comparison operators and AND
        "SELECT name, salary FROM Employee WHERE salary > 3000 AND id < 4;",
        "SELECT * FROM Dept WHERE Location = 'Building B, 2nd floor';",
    ]
    for query in queries:
        print('\n' + query)
        result = execute_query(query, schema)
        if isinstance(result, list):
            for row in result:
                print('  ', row)
            print(f'   -> {len(result)} row(s)')
        else:
            print('   inserted at (page, record):', result)

    print('\nParsed forms of the README examples:')
    print(parse_select_query("SELECT name, salary FROM Employee WHERE id = 3;", schema))
    print(parse_insert_query("INSERT INTO Employee (id, name, salary) VALUES (4, 'Alice', 4500);", schema))
