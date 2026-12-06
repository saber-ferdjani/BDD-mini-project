import ast
import os
import re
import sys


LAB2_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "lab-2"))
if LAB2_DIR not in sys.path:
    sys.path.insert(0, LAB2_DIR)

import structured_records


def _normalize_schema(schema):
    if isinstance(schema, list):
        return schema
    if isinstance(schema, dict):
        if "table_name" in schema:
            return [schema]
        if "tables" in schema:
            return schema["tables"]
    raise TypeError("schema must be a list or a table dictionary.")


def _get_table(table_name, schema):
    for table in _normalize_schema(schema):
        if table["table_name"] == table_name:
            return table
    raise ValueError("Unknown table: " + table_name)


def _get_field(table, field_name):
    for field in table["fields"]:
        if field["name"] == field_name:
            return field
    raise ValueError("Unknown field: " + field_name)


def _split_values(text):
    values = []
    current = []
    quote = None
    escaped = False

    for character in text:
        if escaped:
            current.append(character)
            escaped = False
        elif character == "\\" and quote:
            current.append(character)
            escaped = True
        elif character in ("'", '"'):
            if quote is None:
                quote = character
                current.append(character)
            elif quote == character:
                quote = None
                current.append(character)
            else:
                current.append(character)
        elif character == "," and quote is None:
            value = "".join(current).strip()
            if not value:
                raise ValueError("Empty value in query.")
            values.append(value)
            current = []
        else:
            current.append(character)

    if quote:
        raise ValueError("Unterminated string in query.")

    value = "".join(current).strip()
    if value:
        values.append(value)
    return values


def _parse_value(text):
    text = text.strip()
    if len(text) >= 2 and text[0] in ("'", '"') and text[-1] == text[0]:
        return ast.literal_eval(text)

    lowered = text.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in ("null", "none"):
        return None

    try:
        return ast.literal_eval(text)
    except (SyntaxError, ValueError):
        return text


def parse_select_query(query, schema):
    query = re.sub(r"--.*$", "", query, flags=re.MULTILINE).strip().rstrip(";").strip()

    match = re.fullmatch(
        r"(?is)SELECT\s+(.+?)\s+FROM\s+([A-Za-z_][A-Za-z0-9_]*)"
        r"(?:\s+WHERE\s+(.+))?",
        query,
    )
    if not match:
        raise ValueError("Invalid SELECT query.")

    fields_text, table_name, where_text = match.groups()
    table = _get_table(table_name, schema)

    if fields_text.strip() == "*":
        fields = ["*"]
    else:
        fields = [field.strip() for field in fields_text.split(",")]
        if not fields or any(not field for field in fields):
            raise ValueError("Invalid field list.")

    for field in fields:
        if field != "*":
            _get_field(table, field)

    conditions = []
    if where_text:
        parts = re.split(r"\s+AND\s+", where_text, flags=re.IGNORECASE)
        for part in parts:
            condition_match = re.fullmatch(
                r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*(>=|<=|!=|=|>|<)\s*(.+?)\s*",
                part,
            )
            if not condition_match:
                raise ValueError("Invalid WHERE condition.")

            field_name, operator, value_text = condition_match.groups()
            _get_field(table, field_name)
            conditions.append({
                "field": field_name,
                "operator": operator,
                "value": _parse_value(value_text),
            })

    result = {
        "fields": fields,
        "table": table_name,
        "condition": None,
        "conditions": conditions,
    }

    if len(conditions) == 1:
        result["condition"] = {
            "field": conditions[0]["field"],
            "value": conditions[0]["value"],
        }
    return result


def parse_insert_query(query, schema):
    query = re.sub(r"--.*$", "", query, flags=re.MULTILINE).strip().rstrip(";").strip()

    match = re.fullmatch(
        r"(?is)INSERT\s+INTO\s+([A-Za-z_][A-Za-z0-9_]*)"
        r"\s*\(([^)]+)\)\s*VALUES\s*\((.*)\)",
        query,
    )
    if not match:
        raise ValueError("Invalid INSERT query.")

    table_name, fields_text, values_text = match.groups()
    table = _get_table(table_name, schema)
    fields = [field.strip() for field in fields_text.split(",")]
    values_text_items = _split_values(values_text)

    if not fields or any(not field for field in fields):
        raise ValueError("Invalid field list.")
    if len(fields) != len(values_text_items):
        raise ValueError("Field count does not match value count.")
    if len(set(fields)) != len(fields):
        raise ValueError("Duplicate field in INSERT query.")

    values = []
    for field_name, value_text in zip(fields, values_text_items):
        _get_field(table, field_name)
        values.append(_parse_value(value_text))

    return {
        "table": table_name,
        "fields": fields,
        "values": values,
    }


def _compare(left, operator, right):
    if operator == "=":
        return left == right
    if operator == "!=":
        return left != right

    try:
        if operator == ">":
            return left > right
        if operator == "<":
            return left < right
        if operator == ">=":
            return left >= right
        if operator == "<=":
            return left <= right
    except TypeError:
        return False

    return False


def execute_query(query, schema):
    first_word = query.strip().split(None, 1)[0].upper()

    if first_word == "SELECT":
        parsed = parse_select_query(query, schema)
        records = structured_records.read_all_structured_records(
            parsed["table"],
            schema,
        )

        conditions = parsed["conditions"]
        selected = []
        for record in records:
            if all(
                _compare(
                    record.get(condition["field"]),
                    condition["operator"],
                    condition["value"],
                )
                for condition in conditions
            ):
                if parsed["fields"] == ["*"]:
                    selected.append(record)
                else:
                    selected.append({
                        field: record[field]
                        for field in parsed["fields"]
                    })
        return selected

    if first_word == "INSERT":
        parsed = parse_insert_query(query, schema)
        record = dict(zip(parsed["fields"], parsed["values"]))

        table = _get_table(parsed["table"], schema)
        for field in table["fields"]:
            if field["name"] not in record:
                raise ValueError("Missing field: " + field["name"])

        return structured_records.insert_structured_record(
            parsed["table"],
            schema,
            record,
        )

    raise ValueError("Unsupported query type.")
