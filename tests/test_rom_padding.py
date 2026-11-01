"""Padding removal must prove the whole suffix and preserve every DMA byte."""
import hashlib
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

from ootfa.rom import DMA_TABLE_OFFSET, RomError
from ootfa.rom_padding import PaddingError, trim_oot_rom_padding


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fixture(end=0x120030, total=0x140000, pattern='ramp'):
    data = bytearray(total)
    data[:4] = b'\x80\x37\x12\x40'
    data[0x3B:0x40] = b'CZLE\0'
    struct.pack_into('>IIII', data, DMA_TABLE_OFFSET, 0, end, 0, 0)
    # The DMA table and terminator are already within the single physical file.
    if pattern == 'ramp':
        for pos in range(end, total):
            data[pos] = pos & 255
    return bytes(data)


class PaddingTests(unittest.TestCase):
    def test_address_phase_and_uncompressed_file_end_are_preserved(self):
        data = fixture()
        with patch('ootfa.rom_padding.verify_crc6105', return_value=True) as checksum:
            result, report = trim_oot_rom_padding(data, expected_sha256=digest(data))
        self.assertEqual(len(result), 0x130000)
        self.assertEqual(result, data[:0x130000])
        self.assertEqual(report['last_physical_dma_end'], 0x120030)
        self.assertEqual(report['removed_bytes'], 0x10000)
        self.assertEqual(report['padding_pattern'], 'address-byte-ramp')
        self.assertTrue(report['emulator_validation_required'])
        self.assertEqual(checksum.call_count, 2)

    def test_compressed_physical_end_not_virtual_size_controls_trim(self):
        data = bytearray(fixture(end=0x120030))
        struct.pack_into('>IIII', data, DMA_TABLE_OFFSET, 0, 0x300000, 0, 0x120030)
        with patch('ootfa.rom_padding.verify_crc6105', return_value=True):
            result, report = trim_oot_rom_padding(data, expected_sha256=digest(data))
        self.assertEqual(len(result), 0x130000)
        self.assertEqual(report['last_physical_dma_end'], 0x120030)

    def test_unknown_byte_anywhere_in_suffix_refuses_even_if_not_removed(self):
        original = fixture()
        # Check both retained alignment padding and bytes that would be cut.
        for pos in (0x120031, 0x128000, 0x13FFFF):
            data = bytearray(original); data[pos] ^= 0x80
            with self.subTest(pos=pos), patch('ootfa.rom_padding.verify_crc6105', return_value=True):
                with self.assertRaisesRegex(PaddingError, 'Trailing bytes'):
                    trim_oot_rom_padding(data, expected_sha256=digest(data))

    def test_zero_padding_and_idempotent_no_growth(self):
        data = fixture(pattern='zero')
        with patch('ootfa.rom_padding.verify_crc6105', return_value=True):
            result, report = trim_oot_rom_padding(data, expected_sha256=digest(data))
            again, second = trim_oot_rom_padding(result, expected_sha256=digest(result), alignment=0x800000)
        self.assertEqual(report['padding_pattern'], 'zero')
        self.assertEqual(again, result)
        self.assertEqual(second['removed_bytes'], 0)

    def test_source_hash_identity_checksum_and_alignment_fail_closed(self):
        data = fixture()
        with self.assertRaisesRegex(PaddingError, 'SHA256'):
            trim_oot_rom_padding(data, expected_sha256='0' * 64)
        for alignment in (True, 0, 15, 17, 0x1000000):
            with self.subTest(alignment=alignment), self.assertRaises(PaddingError):
                trim_oot_rom_padding(data, expected_sha256=digest(data), alignment=alignment)
        bad = bytearray(data); bad[0x3F] = 1
        with self.assertRaisesRegex(PaddingError, 'game identity'):
            trim_oot_rom_padding(bad, expected_sha256=digest(bad))
        with patch('ootfa.rom_padding.verify_crc6105', return_value=False):
            with self.assertRaisesRegex(PaddingError, 'checksum'):
                trim_oot_rom_padding(data, expected_sha256=digest(data))

    def test_dma_past_input_or_missing_checksum_prefix_refuses(self):
        data = bytearray(fixture())
        struct.pack_into('>IIII', data, DMA_TABLE_OFFSET, 0, len(data) + 16, 0, 0)
        with patch('ootfa.rom_padding.verify_crc6105', return_value=True):
            with self.assertRaises(RomError):
                trim_oot_rom_padding(data, expected_sha256=digest(data))
        data = fixture(end=0x100000)
        with patch('ootfa.rom_padding.verify_crc6105', return_value=True):
            with self.assertRaisesRegex(PaddingError, 'checksum region'):
                trim_oot_rom_padding(data, expected_sha256=digest(data))

    def test_real_v06_cic_and_all_referenced_prefix_without_writing_rom(self):
        path = Path(__file__).resolve().parents[1] / 'private/ootfa-v4-sample-20261101.z64'
        if not path.exists():
            self.skipTest('Private accepted v0.6 ROM is unavailable')
        data = path.read_bytes()
        result, report = trim_oot_rom_padding(data, expected_sha256=
            'b744f29da3a34a3532fb2787e9a95a31ea0fc42432731c34e6d404d7f6d2051b')
        self.assertEqual(len(result), 33751040)
        self.assertEqual(report['last_physical_dma_end'], 33742704)
        self.assertEqual(report['removed_bytes'], 8192000)
        self.assertEqual(result, data[:len(result)])
        self.assertTrue(report['crc6105_verified'])


if __name__ == '__main__':
    unittest.main()
