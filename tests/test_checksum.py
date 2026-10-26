"""Analytic/synthetic checksum vectors; no game ROM or IPL3 bytes."""

import struct
import unittest
from unittest.mock import patch

from ootfa.checksum import (
    CHECKSUM_END, ChecksumError, calculate_crc6105, fix_crc6105, verify_crc6105,
)


def synthetic_image(fill=0):
    result = bytearray(CHECKSUM_END)
    result[:4] = bytes.fromhex("80371240")
    result[0x1000:] = bytes([fill]) * (CHECKSUM_END - 0x1000)
    return result


class ChecksumTests(unittest.TestCase):
    def test_analytic_zero_vector(self):
        # All accumulators remain the seed; XOR of three seeds is the seed.
        self.assertEqual(calculate_crc6105(bytes(synthetic_image()), verify_cic=False),
                         (0xDF26F436, 0xDF26F436))

    def test_analytic_all_ones_vector(self):
        # 262144 additions of -1 produce total=seed-0x40000 and
        # carry=seed+0x40000; even XOR parity leaves the initial seed.
        self.assertEqual(calculate_crc6105(bytes(synthetic_image(255)), verify_cic=False),
                         (0xDF2EF436, 0xDF26F436))

    def test_rejects_short_or_non_normalized_image(self):
        with self.assertRaisesRegex(ChecksumError, "at least"):
            calculate_crc6105(bytes(0x1000), verify_cic=False)
        wrong = synthetic_image(); wrong[:4] = bytes.fromhex("37804012")
        with self.assertRaisesRegex(ChecksumError, "big-endian"):
            calculate_crc6105(bytes(wrong), verify_cic=False)

    def test_public_operations_reject_unknown_bootcode(self):
        for operation in (calculate_crc6105, fix_crc6105, verify_crc6105):
            with self.subTest(operation=operation.__name__), self.assertRaisesRegex(ChecksumError, "bootcode"):
                operation(bytes(synthetic_image()))

    def test_fix_preserves_input_and_changes_only_header_crc(self):
        # Replace only the identity check: this fixture has no real bootcode.
        original = bytes(synthetic_image())
        with patch("ootfa.checksum._require_cic6105"):
            self.assertFalse(verify_crc6105(original))
            fixed = fix_crc6105(original)
            self.assertTrue(verify_crc6105(fixed))
            self.assertEqual(fixed[:0x10], original[:0x10])
            self.assertEqual(fixed[0x18:], original[0x18:])
            self.assertEqual(original[0x10:0x18], bytes(8))
            self.assertEqual(fix_crc6105(fixed), fixed)

    def test_payload_mutation_is_detected_and_repaired(self):
        with patch("ootfa.checksum._require_cic6105"):
            fixed = fix_crc6105(bytes(synthetic_image()))
            changed = bytearray(fixed)
            changed[0x1000] = 0x10
            self.assertFalse(verify_crc6105(bytes(changed)))
            repaired = fix_crc6105(bytes(changed))
            self.assertTrue(verify_crc6105(repaired))
            self.assertEqual(repaired[0x1000], 0x10)

    def test_fix_normalizes_v64_and_n64_orders(self):
        original = bytes(synthetic_image())
        swapped = bytes(value for i in range(0, len(original), 2) for value in original[i:i + 2][::-1])
        little = bytes(value for i in range(0, len(original), 4) for value in original[i:i + 4][::-1])
        with patch("ootfa.checksum._require_cic6105"):
            expected = fix_crc6105(original)
            self.assertEqual(fix_crc6105(swapped), expected)
            self.assertEqual(fix_crc6105(little), expected)

    def test_bytes_after_protected_range_do_not_affect_checksum(self):
        original = bytes(synthetic_image())
        crc = calculate_crc6105(original, verify_cic=False)
        self.assertEqual(calculate_crc6105(original + b"more", verify_cic=False), crc)


if __name__ == "__main__":
    unittest.main()
