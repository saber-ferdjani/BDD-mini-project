import os
import tempfile
import unittest

import heap_file


class HeapFileTests(unittest.TestCase):
    def setUp(self):
        temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        self.file_name = os.path.join(temp_directory.name, "heap.bin")
        heap_file.create_heap_file(self.file_name)

    def test_empty_page_layout(self):
        page = heap_file._create_empty_page()

        self.assertEqual(len(page), heap_file.PAGE_SIZE)
        self.assertEqual(heap_file.calculate_free_space(page), 4092)

    def test_insert_and_read_record(self):
        heap_file.insert_record_to_file(self.file_name, b"BBBBBB")

        self.assertEqual(
            heap_file.get_record_from_file(self.file_name, 0, 0),
            b"BBBBBB",
        )
        self.assertEqual(
            heap_file.get_all_record_from_file(self.file_name),
            [b"BBBBBB"],
        )

    def test_insert_multiple_records_in_insertion_order(self):
        heap_file.insert_record_to_file(self.file_name, b"first")
        heap_file.insert_record_to_file(self.file_name, b"second")

        records = heap_file.get_all_record_from_file(self.file_name)

        self.assertEqual(records, [b"first", b"second"])

    def test_multiple_pages_are_created_when_needed(self):
        record = b"A" * 3000
        heap_file.insert_record_to_file(self.file_name, record)
        heap_file.insert_record_to_file(self.file_name, record)

        self.assertEqual(
            os.path.getsize(self.file_name),
            2 * heap_file.PAGE_SIZE,
        )
        self.assertEqual(
            heap_file.get_all_record_from_file(self.file_name),
            [record, record],
        )


if __name__ == "__main__":
    unittest.main()
