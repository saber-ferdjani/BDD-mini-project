import json
import os
import struct
import sys

# Lab 01 code is imported from its own folder
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lab01-AdvDB'))
from lab01_solution import create_heap_file, insert_record_to_file, get_all_record_from_file

SCHEMA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.json')



# Schema helpers

def load_schema(path=SCHEMA_FILE):
    """Load the list of table descriptions from the JSON file."""
    with open(path) as f:
        return json.load(f)


def get_table(table_name, schema):
    """Return the description of table_name from the schema."""
    for table in schema:
        if table['table_name'] == table_name:
            return table
    raise ValueError(f"Table '{table_name}' is not in the schema.")


def parse_type(field_type):
    """'char(20)' -> ('char', 20)   |   'int' -> ('int', None)"""
    if '(' in field_type:
        base, size = field_type.rstrip(')').split('(')
        return base, int(size)
    return field_type, None


# One value <-> bytes

def encode_value(value, field_type):
    """Convert one value to bytes according to its type."""
    base, size = parse_type(field_type)

    if base == 'int':
        return struct.pack('>i', value)
    if base == 'float':
        return struct.pack('>f', value)

    if base in ('char', 'varchar'):
        data = value.encode('utf-8')
        if len(data) > size:
            raise ValueError(f"'{value}' is longer than {field_type}.")
        if base == 'char':
            return data.ljust(size, b'\x00')     # fixed length: pad with null bytes
        return bytes([len(data)]) + data         # variable length: length byte + content

    raise ValueError(f"Unknown type '{field_type}'.")


def decode_value(record_bytes, pos, field_type):
    """Read one value starting at pos. Returns (value, position after the value)."""
    base, size = parse_type(field_type)

    if base == 'int':
        return struct.unpack_from('>i', record_bytes, pos)[0], pos + 4
    if base == 'float':
        return struct.unpack_from('>f', record_bytes, pos)[0], pos + 4
    if base == 'char':
        data = record_bytes[pos:pos + size]
        return data.rstrip(b'\x00').decode('utf-8'), pos + size
    if base == 'varchar':
        length = record_bytes[pos]
        data = record_bytes[pos + 1:pos + 1 + length]
        return data.decode('utf-8'), pos + 1 + length

    raise ValueError(f"Unknown type '{field_type}'.")


# 1. Encode a record (dictionary -> bytes)

def encode_record(record_dict, table_name, schema) -> bytes:
    """Convert a Python dictionary record into binary form using the table description."""
    record = b''
    for field in get_table(table_name, schema)['fields']:
        name = field['name']
        if name not in record_dict:
            raise ValueError(f"Missing value for field '{name}'.")
        record += encode_value(record_dict[name], field['type'])
    return record


# 2. Decode a record (bytes -> dictionary)

def decode_record(record_bytes, table_name, schema) -> dict:
    """Convert a binary record into a Python dictionary using the table description."""
    record, pos = {}, 0
    for field in get_table(table_name, schema)['fields']:
        record[field['name']], pos = decode_value(record_bytes, pos, field['type'])
    return record


# 3. Insert a structured record into the heap file

def insert_structured_record(table_name, schema, record_dict):
    """Encode a structured record and insert it into the table's heap file.
    Returns (page_number, record_id)."""
    file_name = get_table(table_name, schema)['file_name']
    if not os.path.exists(file_name):
        create_heap_file(file_name)
    return insert_record_to_file(file_name, encode_record(record_dict, table_name, schema))


# 4. Read all structured records from the heap file

def read_all_structured_records(table_name, schema):
    """Retrieve and decode all structured records of the table's heap file."""
    file_name = get_table(table_name, schema)['file_name']
    if not os.path.exists(file_name):
        return []
    return [decode_record(record_bytes, table_name, schema)
            for record_bytes in get_all_record_from_file(file_name)]


# Demo

if __name__ == '__main__':
    schema = load_schema()

    # start with empty table files
    for table in schema:
        create_heap_file(table['file_name'])

    employees = [
        {'id': 1, 'name': 'Alice', 'salary': 4500.0},
        {'id': 2, 'name': 'Bob', 'salary': 3200.5},
        {'id': 3, 'name': 'Charlie', 'salary': 5100.25},
    ]
    depts = [
        {'id': 10, 'name': 'Research', 'Location': 'Building A'},
        {'id': 20, 'name': 'Sales', 'Location': 'Building B, 2nd floor'},
    ]
    for employee in employees:
        insert_structured_record('Employee', schema, employee)
    for dept in depts:
        insert_structured_record('Dept', schema, dept)

    encoded = encode_record(employees[0], 'Employee', schema)
    print(f'Encoded Employee ({len(encoded)} bytes):', encoded.hex(' '))
    print('Decoded back:', decode_record(encoded, 'Employee', schema))

    print('\nAll employees:')
    for record in read_all_structured_records('Employee', schema):
        print(' ', record)

    print('\nAll departments:')
    for record in read_all_structured_records('Dept', schema):
        print(' ', record)
