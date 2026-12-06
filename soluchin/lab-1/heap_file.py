import os
import struct


PAGE_SIZE = 4096
SLOT_COUNT_OFFSET = 4092
FREE_SPACE_OFFSET = 4094
FOOTER_SIZE = 4
SLOT_SIZE = 4


def create_heap_file(file_name):
    with open(file_name, "wb"):
        pass


def read_page(file_name, page_number):
    file_size = os.path.getsize(file_name)
    last_page_number = file_size // PAGE_SIZE - 1

    if page_number < 0 or page_number > last_page_number:
        raise ValueError("Page does not exist in the file.")

    with open(file_name, "rb") as f:
        f.seek(page_number * PAGE_SIZE)
        page_data = f.read(PAGE_SIZE)

    if len(page_data) != PAGE_SIZE:
        raise ValueError("The file contains an incomplete page.")

    return page_data


def append_page(file_name, page_data):
    if len(page_data) != PAGE_SIZE:
        raise ValueError("Page data must be exactly 4096 bytes.")

    with open(file_name, "ab") as f:
        f.write(page_data)


def write_page(file_name, page_number, page_data):
    if len(page_data) != PAGE_SIZE:
        raise ValueError("Page data must be exactly 4096 bytes.")

    file_size = os.path.getsize(file_name)
    last_page_number = file_size // PAGE_SIZE - 1

    if page_number < 0 or page_number > last_page_number:
        raise ValueError("Page does not exist in the file.")

    with open(file_name, "r+b") as f:
        f.seek(page_number * PAGE_SIZE)
        f.write(page_data)


def Calculate_free_space(page_data):
    return calculate_free_space(page_data)


def calculate_free_space(page_data):
    if len(page_data) != PAGE_SIZE:
        raise ValueError("Page data must be exactly 4096 bytes.")

    page = bytearray(page_data)
    free_offset = struct.unpack(">H", page[FREE_SPACE_OFFSET:PAGE_SIZE])[0]
    slot_count = struct.unpack(
        ">H",
        page[SLOT_COUNT_OFFSET:FREE_SPACE_OFFSET],
    )[0]

    slot_table_start = SLOT_COUNT_OFFSET - SLOT_SIZE * slot_count
    return slot_table_start - free_offset


def _create_empty_page():
    page = bytearray(b"\x00" * PAGE_SIZE)
    struct.pack_into(">H", page, SLOT_COUNT_OFFSET, 0)
    struct.pack_into(">H", page, FREE_SPACE_OFFSET, 0)
    return page


def insert_record_data_to_page_data(page_data, record_data):
    if len(page_data) != PAGE_SIZE:
        raise ValueError("Page data must be exactly 4096 bytes.")
    if not isinstance(record_data, (bytes, bytearray)):
        raise TypeError("record_data must be bytes or bytearray.")
    if len(record_data) > 65535:
        raise ValueError("A record must fit inside a 2-byte length field.")

    page = bytearray(page_data)
    free_offset = struct.unpack(">H", page[FREE_SPACE_OFFSET:PAGE_SIZE])[0]
    slot_count = struct.unpack(
        ">H",
        page[SLOT_COUNT_OFFSET:FREE_SPACE_OFFSET],
    )[0]

    slot_table_start = SLOT_COUNT_OFFSET - SLOT_SIZE * slot_count
    free_space = slot_table_start - free_offset

    if len(record_data) + SLOT_SIZE > free_space:
        raise ValueError("Not enough free space in the page.")

    record_offset = free_offset
    record_length = len(record_data)
    page[record_offset:record_offset + record_length] = record_data

    new_slot_position = slot_table_start - SLOT_SIZE
    struct.pack_into(">H", page, new_slot_position, record_offset)
    struct.pack_into(">H", page, new_slot_position + 2, record_length)

    struct.pack_into(">H", page, SLOT_COUNT_OFFSET, slot_count + 1)
    struct.pack_into(">H", page, FREE_SPACE_OFFSET, free_offset + record_length)

    return bytes(page)


def insert_record_to_file(file_name, record_data):
    if not os.path.exists(file_name):
        create_heap_file(file_name)

    file_size = os.path.getsize(file_name)
    page_count = file_size // PAGE_SIZE

    for page_number in range(page_count):
        page_data = read_page(file_name, page_number)
        free_space = calculate_free_space(page_data)
        if len(record_data) + SLOT_SIZE <= free_space:
            updated_page = insert_record_data_to_page_data(
                page_data,
                record_data,
            )
            write_page(file_name, page_number, updated_page)
            return page_number

    empty_page = insert_record_data_to_page_data(
        bytes(_create_empty_page()),
        record_data,
    )
    append_page(file_name, empty_page)
    return page_count


def get_record_from_page(page_data, record_id):
    if len(page_data) != PAGE_SIZE:
        raise ValueError("Page data must be exactly 4096 bytes.")

    page = bytearray(page_data)
    slot_count = struct.unpack(
        ">H",
        page[SLOT_COUNT_OFFSET:FREE_SPACE_OFFSET],
    )[0]

    if not isinstance(record_id, int):
        raise TypeError("record_id must be an integer.")
    if record_id < 0 or record_id >= slot_count:
        raise ValueError("Invalid record ID.")

    slot_position = SLOT_COUNT_OFFSET - SLOT_SIZE * (record_id + 1)
    record_offset = struct.unpack(">H", page[slot_position:slot_position + 2])[0]
    record_length = struct.unpack(
        ">H",
        page[slot_position + 2:slot_position + 4],
    )[0]

    end = record_offset + record_length
    if record_offset >= SLOT_COUNT_OFFSET or end > SLOT_COUNT_OFFSET:
        raise ValueError("Invalid record offset in slot table.")

    return bytes(page[record_offset:end])


def get_record_from_file(file_name, page_number, record_id):
    page_data = read_page(file_name, page_number)
    return get_record_from_page(page_data, record_id)


def get_all_record_from_page(page_data):
    if len(page_data) != PAGE_SIZE:
        raise ValueError("Page data must be exactly 4096 bytes.")

    page = bytearray(page_data)
    slot_count = struct.unpack(
        ">H",
        page[SLOT_COUNT_OFFSET:FREE_SPACE_OFFSET],
    )[0]

    return [
        get_record_from_page(page_data, record_id)
        for record_id in range(slot_count)
    ]


def get_all_record_from_file(file_name):
    if not os.path.exists(file_name):
        return []

    file_size = os.path.getsize(file_name)
    page_count = file_size // PAGE_SIZE
    records = []

    for page_number in range(page_count):
        page_data = read_page(file_name, page_number)
        records.extend(get_all_record_from_page(page_data))

    return records
