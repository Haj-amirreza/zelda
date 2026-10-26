"""Synthetic-only tests: no Nintendo code, ROM, or dialogue fixtures."""

import hashlib
import struct
import unittest

from ootfa.rom import (
    DmaEntry, RomError, decompress_rom, decompress_yaz0, extract_dma_file,
    extract_english_messages, inspect_rom, normalize_rom, parse_message_table,
    read_dma_table,
)


def image(size=0x100):
    result = bytearray(size)
    result[:4] = bytes.fromhex("80371240")
    result[0x20:0x34] = b"SYNTHETIC TEST IMAGE"
    result[0x3B:0x40] = b"NZZE\0"
    return result


def yaz0(size, payload):
    return b"Yaz0" + struct.pack(">I", size) + bytes(8) + payload


class ByteOrderTests(unittest.TestCase):
    def test_all_orders_have_same_normalized_digest(self):
        original = bytes(image())
        swapped = bytes(b for i in range(0, len(original), 2) for b in original[i:i + 2][::-1])
        little = bytes(b for i in range(0, len(original), 4) for b in original[i:i + 4][::-1])
        for order, data in (("z64", original), ("v64", swapped), ("n64", little)):
            with self.subTest(order=order):
                self.assertEqual(normalize_rom(data), original)
                metadata = inspect_rom(data)
                self.assertEqual(metadata["input_byte_order"], order)
                self.assertEqual(metadata["md5"], hashlib.md5(original).hexdigest())
                self.assertFalse(metadata["supported_original"])
                self.assertEqual(metadata["game_code"], "NZZE")
                self.assertEqual(metadata["region"], "E")

    def test_rejects_short_unknown_and_misaligned(self):
        for invalid in (b"", bytes(64), bytes(image()) + b"x"):
            with self.subTest(length=len(invalid)), self.assertRaises(RomError):
                normalize_rom(invalid)

    def test_refuses_extraction_for_unknown_image(self):
        with self.assertRaisesRegex(RomError, "original USA"):
            extract_english_messages(bytes(image()))


class Yaz0Tests(unittest.TestCase):
    def test_literal_and_alignment_padding(self):
        self.assertEqual(decompress_yaz0(yaz0(3, b"\xE0abc\0\0")), b"abc")

    def test_overlapping_backreference(self):
        self.assertEqual(decompress_yaz0(yaz0(6, b"\x80A\x30\0")), b"AAAAAA")

    def test_extended_backreference(self):
        self.assertEqual(decompress_yaz0(yaz0(19, b"\x80A\0\0\0")), b"A" * 19)

    def test_empty_stream(self):
        self.assertEqual(decompress_yaz0(yaz0(0, b"")), b"")

    def test_rejects_corrupt_streams(self):
        for data in (
            b"Yaz0", yaz0(1, b""), yaz0(1, b"\x80"),
            yaz0(3, b"\0\x10\0"),  # Before beginning of output.
            yaz0(2, b"\x80A\x10\0"),  # Copy overruns declared output.
            yaz0(0xFFFFFFFF, b""),
        ):
            with self.subTest(data=data.hex()), self.assertRaises(RomError):
                decompress_yaz0(data)

    def test_rejects_dma_size_mismatch(self):
        with self.assertRaisesRegex(RomError, "disagrees"):
            decompress_yaz0(yaz0(0, b""), expected_size=4)


class DmaTests(unittest.TestCase):
    def test_extraction_and_relocation(self):
        data = image(0x200)
        # makerom covers the table; one compressed file moves from 0x180 to 0x1000.
        struct.pack_into(">IIII", data, 0x80, 0, 0x100, 0, 0)
        compressed = yaz0(6, b"\x80A\x30\0")
        struct.pack_into(">IIII", data, 0x90, 0x1000, 0x1006, 0x180, 0x180 + len(compressed))
        struct.pack_into(">IIII", data, 0xA0, 0x1100, 0x1104, 0xFFFFFFFF, 0xFFFFFFFF)
        data[0x180:0x180 + len(compressed)] = compressed
        entries = read_dma_table(bytes(data), 0x80)
        self.assertEqual(len(entries), 3)
        self.assertEqual(extract_dma_file(bytes(data), entries[1]), b"A" * 6)
        self.assertEqual(extract_dma_file(bytes(data), entries[2]), bytes(4))
        result = decompress_rom(bytes(data), 0x80)
        self.assertEqual(len(result), 0x2000)
        self.assertEqual(result[0x1000:0x1006], b"A" * 6)
        relocated = read_dma_table(result, 0x80)
        self.assertEqual(relocated[1], DmaEntry(0x1000, 0x1006, 0x1000, 0))
        self.assertTrue(relocated[2].is_syms)
        self.assertEqual(decompress_rom(result, 0x80), result)

    def test_rejects_unterminated_and_bad_ranges(self):
        with self.assertRaises(RomError):
            read_dma_table(bytes(image()), 0x100)
        for entry in (
            (8, 4, 0, 0), (0, 0x8000000, 0, 0),
            (0, 4, 0x1000, 0), (0, 4, 0x80, 0x70),
            (0, 4, 0xFFFFFFFF, 0),
        ):
            data = image()
            struct.pack_into(">IIII", data, 0x80, *entry)
            with self.subTest(entry=entry), self.assertRaises(RomError):
                read_dma_table(bytes(data), 0x80)


class MessageTableTests(unittest.TestCase):
    def test_raw_control_and_padding_preserved(self):
        # Deliberately synthetic bytes, not game dialogue.
        text = b"abc\x02\0xyz\x01\x02\0"
        code = struct.pack(">HBxI", 1, 0x23, 0x07000000)
        code += struct.pack(">HBxI", 2, 0x10, 0x07000005)
        code += struct.pack(">HBxI", 0xFFFF, 0, 0)
        messages = parse_message_table(code, text, 0)
        self.assertEqual(messages, [
            {"id": "0x0001", "box_type": 2, "box_position": 3, "data_hex": text[:5].hex()},
            {"id": "0x0002", "box_type": 1, "box_position": 0, "data_hex": text[5:].hex()},
        ])

    def test_rejects_bad_table(self):
        end = struct.pack(">HBxI", 0xFFFF, 0, 0)
        for code in (
            b"", struct.pack(">HBxI", 1, 0, 0x08000000) + end,
            struct.pack(">HBxI", 1, 0, 0x07000004) + end,
            struct.pack(">HBxI", 1, 0, 0x07000002) + struct.pack(">HBxI", 2, 0, 0x07000001) + end,
            struct.pack(">HBxI", 1, 0, 0x07000000) * 2 + end,
        ):
            with self.subTest(code=code.hex()), self.assertRaises(RomError):
                parse_message_table(code, b"abc", 0)


if __name__ == "__main__":
    unittest.main()
