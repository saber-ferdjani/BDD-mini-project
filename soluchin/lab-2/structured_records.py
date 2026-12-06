import os
import re
import struct
import sys


LAB1_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "lab-1"))
if LAB1_DIR not in sys.path:
    sys.path.insert(0, LAB1_DIR)

import heap_file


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


def _field_size(field_type):
    if field_type == "int":
        return 4
    if field_type == "float":
        return 4

    match = re.fullmatch(r"(char|varchar)\((\d+)\)", field_type)
    if not match:
        raise ValueError("Unsupported field type: " + field_type)

    kind, size = match.groups()
    size = int(size)
    if size < 1:
        raise ValueError("Field size must be greater than zero.")
    if kind == "varchar":
        return size + 1
    return size


def encode_record(record_dict, table_name, schema):
    if not isinstance(record_dict, dict):
        raise TypeError("record_dict must be a dictionary.")

    table = _get_table(table_name, schema)
    encoded = bytearray()

    for field in table["fields"]:
        name = field["name"]
        field_type = field["type"]

        if name not in record_dict:
            raise ValueError("Missing field: " + name)

        value = record_dict[name]

        if field_type == "int":
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError("Field '" + name + "' must be an integer.")
            encoded.extend(struct.pack(">i", value))

        elif field_type == "float":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise TypeError("Field '" + name + "' must be a number.")
            encoded.extend(struct.pack(">f", value))

        else:
            match = re.fullmatch(r"(char|varchar)\((\d+)\)", field_type)
            if not match:
                raise ValueError("Unsupported field type: " + field_type)

            kind, size_text = match.groups()
            size = int(size_text)
            if not isinstance(value, str):
                raise TypeError("Field '" + name + "' must be a string.")

            raw = value.encode("utf-8")
            if kind == "char":
                if len(raw) > size:
                    raise ValueError(
                        "Value for '" + name + "' exceeds char(" + str(size) + ")."
                    )
                encoded.extend(raw)
                encoded.extend(b"\x00" * (size - len(raw)))
            else:
                if len(raw) > size:
                    raise ValueError(
                        "Value for '" + name + "' exceeds varchar(" + str(size) + ")."
                    )
                encoded.append(len(raw))
                encoded.extend(raw)
                encoded.extend(b"\x00" * (size - len(raw)))

    return bytes(encoded)


def decode_record(record_bytes, table_name, schema):
    if not isinstance(record_bytes, (bytes, bytearray)):
        raise TypeError("record_bytes must be bytes or bytearray.")

    table = _get_table(table_name, schema)
    offset = 0
    record = {}

    for field in table["fields"]:
        name = field["name"]
        field_type = field["type"]

        if field_type == "int":
            if offset + 4 > len(record_bytes):
                raise ValueError("Record is too short.")
            record[name] = struct.unpack(">i", record_bytes[offset:offset + 4])[0]
            offset += 4

        elif field_type == "float":
            if offset + 4 > len(record_bytes):
                raise ValueError("Record is too short.")
            record[name] = struct.unpack(">f", record_bytes[offset:offset + 4])[0]
            offset += 4

        else:
            match = re.fullmatch(r"(char|varchar)\((\d+)\)", field_type)
            if not match:
                raise ValueError("Unsupported field type: " + field_type)

            kind, size_text = match.groups()
            size = int(size_text)

            if kind == "char":
                if offset + size > len(record_bytes):
                    raise ValueError("Record is too short.")
                raw = bytes(record_bytes[offset:offset + size])
                offset += size
            else:
                if offset + 1 + size > len(record_bytes):
                    raise ValueError("Record is too short.")
                length = record_bytes[offset]
                if length > size:
                    raise ValueError("Invalid varchar length in record.")
                raw = bytes(record_bytes[offset + 1:offset + 1 + length])
                offset += size + 1

            record[name] = raw.decode("utf-8").rstrip("\x00").rstrip(" ")

    if offset != len(record_bytes):
        raise ValueError("Record contains unexpected trailing bytes.")

    return record


def insert_structured_record(table_name, schema, record_dict):
    table = _get_table(table_name, schema)
    if "file_name" not in table:
        raise ValueError("Table has no file_name.")

    file_name = table["file_name"]
    record_bytes = encode_record(record_dict, table_name, schema)
    return heap_file.insert_record_to_file(file_name, record_bytes)


def read_all_structured_records(table_name, schema):
    table = _get_table(table_name, schema)
    if "file_name" not in table:
        raise ValueError("Table has no file_name.")

    file_name = table["file_name"]
    record_bytes = heap_file.get_all_record_from_file(file_name)
    return [
        decode_record(record, table_name, schema)
        for record in record_bytes
    ]
