import os
import struct

PAGE_SIZE = 4096   # Each page is 4 KB
FOOTER_SIZE = 4    # free space offset (2 bytes) + slot count (2 bytes)
SLOT_SIZE = 4      # record offset (2 bytes) + record length (2 bytes)


# ============================================================
# Part 1: given functions for the heap file
# ============================================================

def create_heap_file(file_name):
    """Create a new empty heap file."""
    with open(file_name, 'wb'):
        pass


def read_page(file_name, page_number):
    """Read a specific page (4 KB) from the heap file given the page number."""
    last_page_number = os.path.getsize(file_name) // PAGE_SIZE - 1
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")

    with open(file_name, 'rb') as f:
        f.seek(page_number * PAGE_SIZE)
        return f.read(PAGE_SIZE)


def append_page(file_name, page_data):
    """Append the provided page data to the end of the file."""
    if len(page_data) != PAGE_SIZE:
        raise ValueError(f"Page data must be exactly {PAGE_SIZE} bytes.")

    with open(file_name, 'ab') as f:
        f.write(page_data)


def write_page(file_name, page_number, page_data):
    """Write data to a specific page in the heap file."""
    last_page_number = os.path.getsize(file_name) // PAGE_SIZE - 1
    if page_number > last_page_number:
        raise ValueError(f"Page {page_number} does not exist in the file.")
    if len(page_data) != PAGE_SIZE:
        raise ValueError(f"Data must be exactly {PAGE_SIZE} bytes long.")

    with open(file_name, 'r+b') as f:
        f.seek(page_number * PAGE_SIZE)
        f.write(page_data)


def page_count(file_name):
    """Number of pages in the file."""
    return os.path.getsize(file_name) // PAGE_SIZE


# ============================================================
# Helpers to read the page footer and the slot table
# ============================================================

def get_footer(page_data):
    """Return (free_space_offset, slot_count) from the last 4 bytes of the page."""
    slot_count, free_offset = struct.unpack_from('>HH', page_data, PAGE_SIZE - FOOTER_SIZE)
    return free_offset, slot_count


def slot_position(record_id):
    """Byte position of the slot entry of record_id (slot 0 is next to the footer)."""
    return PAGE_SIZE - FOOTER_SIZE - SLOT_SIZE * (record_id + 1)


# ============================================================
# 1. Calculate the free space in a page
# ============================================================

def Calculate_free_space(page_data):
    """Free bytes between the end of the records and the start of the slot table."""
    free_offset, slot_count = get_footer(page_data)
    slot_table_start = PAGE_SIZE - FOOTER_SIZE - SLOT_SIZE * slot_count
    return slot_table_start - free_offset


# ============================================================
# 2. Insert a record
# ============================================================

def insert_record_data_to_page_data(page_data, record_data):
    """Insert record_data into page_data and return the new page (bytes)."""
    record_length = len(record_data)

    # check the free space vs record length (+ 4 bytes for its new slot entry)
    if record_length + SLOT_SIZE > Calculate_free_space(page_data):
        raise ValueError("Not enough free space in the page for this record.")

    # get the free space offset and slot count
    free_offset, slot_count = get_footer(page_data)
    page = bytearray(page_data)

    # insert record_data starting from the free space offset
    page[free_offset:free_offset + record_length] = record_data

    # add the new slot entry (offset, length) of the inserted record
    struct.pack_into('>HH', page, slot_position(slot_count), free_offset, record_length)

    # update slot count and free space offset
    struct.pack_into('>HH', page, PAGE_SIZE - FOOTER_SIZE,
                     slot_count + 1, free_offset + record_length)

    return bytes(page)


def insert_record_to_file(file_name, record_data):
    """Insert a record into the file. Returns (page_number, record_id)."""
    # look for a page that has enough free space
    for page_number in range(page_count(file_name)):
        page_data = read_page(file_name, page_number)
        if Calculate_free_space(page_data) >= len(record_data) + SLOT_SIZE:
            record_id = get_footer(page_data)[1]
            write_page(file_name, page_number,
                       insert_record_data_to_page_data(page_data, record_data))
            return page_number, record_id

    # file is empty or every page is full: append a new empty page
    new_page = insert_record_data_to_page_data(b'\x00' * PAGE_SIZE, record_data)
    append_page(file_name, new_page)
    return page_count(file_name) - 1, 0


# ============================================================
# 3. Get a record
# ============================================================

def get_record_from_page(page_data, record_id):
    """Retrieve a record from page_data given its record ID (slot number)."""
    _, slot_count = get_footer(page_data)
    if not 0 <= record_id < slot_count:
        raise ValueError(f"Record {record_id} does not exist in the page.")

    offset, length = struct.unpack_from('>HH', page_data, slot_position(record_id))
    return page_data[offset:offset + length]


def get_record_from_file(file_name, page_number, record_id):
    """Retrieve a record from the given page of the heap file."""
    return get_record_from_page(read_page(file_name, page_number), record_id)


# ============================================================
# 4. Get all records
# ============================================================

def get_all_record_from_page(page_data, record_id=None):
    """Retrieve all records stored in page_data.
    record_id is not used: it is accepted only because the README's signature has it."""
    _, slot_count = get_footer(page_data)
    return [get_record_from_page(page_data, i) for i in range(slot_count)]


def get_all_record_from_file(file_name):
    """Retrieve all records of the heap file, page by page."""
    records = []
    for page_number in range(page_count(file_name)):
        records.extend(get_all_record_from_page(read_page(file_name, page_number)))
    return records


# ============================================================
# Demo: reproduces the example page of the lab (AAAAA, BBBBBB)
# ============================================================

if __name__ == '__main__':
    FILE = 'heap_file.bin'
    create_heap_file(FILE)

    print('Inserted at (page, record):', insert_record_to_file(FILE, b'AAAAA'))
    print('Inserted at (page, record):', insert_record_to_file(FILE, b'BBBBBB'))

    page = read_page(FILE, 0)
    print('Free space   :', Calculate_free_space(page))
    print('Last 12 bytes:', page[-12:].hex(' '))
    print('Record (0, 1):', get_record_from_file(FILE, 0, 1))
    print('All records  :', get_all_record_from_file(FILE))
