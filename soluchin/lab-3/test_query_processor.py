import os
import sys
import tempfile
import unittest


sys.path.insert(0, os.path.dirname(__file__))
import query_processor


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
]


class QueryProcessorTests(unittest.TestCase):
    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        SCHEMA[0]["file_name"] = os.path.join(
            temp_directory.name,
            "employee.bin",
        )

    def test_parse_select_query(self):
        parsed = query_processor.parse_select_query(
            "SELECT name, salary FROM Employee WHERE id = 3;",
            SCHEMA,
        )

        self.assertEqual(parsed["fields"], ["name", "salary"])
        self.assertEqual(parsed["table"], "Employee")
        self.assertEqual(
            parsed["condition"],
            {"field": "id", "value": 3},
        )

    def test_parse_insert_query(self):
        parsed = query_processor.parse_insert_query(
            "INSERT INTO Employee (id, name, salary) VALUES (4, 'Alice', 4500);",
            SCHEMA,
        )

        self.assertEqual(parsed["table"], "Employee")
        self.assertEqual(parsed["fields"], ["id", "name", "salary"])
        self.assertEqual(parsed["values"], [4, "Alice", 4500])

    def test_insert_and_select(self):
        query_processor.execute_query(
            "INSERT INTO Employee (id, name, salary) VALUES (4, 'Alice', 4500);",
            SCHEMA,
        )
        query_processor.execute_query(
            "INSERT INTO Employee (id, name, salary) VALUES (5, 'Bob', 5200);",
            SCHEMA,
        )

        result = query_processor.execute_query(
            "SELECT name, salary FROM Employee WHERE salary >= 5000;",
            SCHEMA,
        )

        self.assertEqual(result, [{"name": "Bob", "salary": 5200.0}])

    def test_and_condition(self):
        query_processor.execute_query(
            "INSERT INTO Employee (id, name, salary) VALUES (4, 'Alice', 4500);",
            SCHEMA,
        )

        result = query_processor.execute_query(
            "SELECT * FROM Employee WHERE id >= 4 AND salary < 5000;",
            SCHEMA,
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["name"], "Alice")


if __name__ == "__main__":
    unittest.main()
