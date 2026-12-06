import os
import sys
import tempfile
import unittest


sys.path.insert(0, os.path.dirname(__file__))
import structured_records


SCHEMA = [
    {
        "table_name": "Employee",
        "file_name": "",
        "fields": [
            {"name": "id", "type": "int"},
            {"name": "name", "type": "char(20)"},
            {"name": "salary", "type": "float"},
        ],
    },
    {
        "table_name": "Dept",
        "file_name": "",
        "fields": [
            {"name": "id", "type": "int"},
            {"name": "name", "type": "char(20)"},
            {"name": "Location", "type": "varchar(40)"},
        ],
    },
]


class StructuredRecordTests(unittest.TestCase):
    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        SCHEMA[0]["file_name"] = os.path.join(
            temp_directory.name,
            "employee.bin",
        )
        SCHEMA[1]["file_name"] = os.path.join(
            temp_directory.name,
            "dept.bin",
        )

    def test_encode_and_decode_employee(self):
        record = {"id": 12, "name": "Alice", "salary": 4500.5}

        encoded = structured_records.encode_record(
            record,
            "Employee",
            SCHEMA,
        )

        self.assertEqual(len(encoded), 28)
        self.assertEqual(
            structured_records.decode_record(
                encoded,
                "Employee",
                SCHEMA,
            ),
            record,
        )

    def test_encode_and_decode_varchar(self):
        record = {"id": 1, "name": "IT", "Location": "Algiers"}
        encoded = structured_records.encode_record(record, "Dept", SCHEMA)

        self.assertEqual(
            structured_records.decode_record(encoded, "Dept", SCHEMA),
            record,
        )

    def test_insert_and_read_structured_records(self):
        structured_records.insert_structured_record(
            "Employee",
            SCHEMA,
            {"id": 12, "name": "Alice", "salary": 4500.5},
        )
        structured_records.insert_structured_record(
            "Employee",
            SCHEMA,
            {"id": 13, "name": "Bob", "salary": 5000},
        )

        records = structured_records.read_all_structured_records(
            "Employee",
            SCHEMA,
        )

        self.assertEqual(records[0]["id"], 12)
        self.assertEqual(records[0]["name"], "Alice")
        self.assertEqual(records[1]["id"], 13)
        self.assertEqual(records[1]["name"], "Bob")


if __name__ == "__main__":
    unittest.main()
