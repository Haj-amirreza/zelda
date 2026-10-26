"""Synthetic BPS fixtures: no game code, ROMs, or extracted assets."""

import random
import struct
import unittest
import zlib

from ootfa.bps import BpsError, apply_patch, create_patch


def fixture(source, target, body):
    """Build a tiny fixture from independently hand-encoded BPS instructions."""
    assert len(source) < 128 and len(target) < 128
    patch = b"BPS1" + bytes([len(source) | 0x80, len(target) | 0x80, 0x80]) + body
    patch += struct.pack("<II", zlib.crc32(source), zlib.crc32(target))
    return patch + struct.pack("<I", zlib.crc32(patch))


def replace_footer(patch, source_crc=None, target_crc=None):
    result = bytearray(patch)
    if source_crc is not None:
        result[-12:-8] = struct.pack("<I", source_crc)
    if target_crc is not None:
        result[-8:-4] = struct.pack("<I", target_crc)
    result[-4:] = struct.pack("<I", zlib.crc32(result[:-4]))
    return bytes(result)


class BpsTests(unittest.TestCase):
    def test_known_literal_fixture(self):
        # TargetRead length=3 => ((3-1)<<2)|1 = 9 => 0x89.
        patch = fixture(b"", b"abc", b"\x89abc")
        self.assertEqual(create_patch(b"", b"abc"), patch)
        self.assertEqual(apply_patch(b"", patch), b"abc")

    def test_source_read_fixture(self):
        # SourceRead length=3 => 8 => 0x88.
        self.assertEqual(apply_patch(b"abc", fixture(b"abc", b"abc", b"\x88")), b"abc")

    def test_source_copy_forward_and_backward(self):
        # Copy 4 at +2; cursor becomes 6. Copy 2 at -6.
        patch = fixture(b"abcdef", b"cdefab", b"\x8e\x84\x86\x8d")
        self.assertEqual(apply_patch(b"abcdef", patch), b"cdefab")

    def test_overlapping_target_copy(self):
        # Literal 2; TargetCopy length 6, relative offset 0.
        patch = fixture(b"", b"abababab", b"\x85ab\x97\x80")
        self.assertEqual(apply_patch(b"", patch), b"abababab")

    def test_target_copy_backward(self):
        # Literal ab; copy ab at 0; cursor now 2, move back 2 and copy ab again.
        patch = fixture(b"", b"ababab", b"\x85ab\x87\x80\x87\x85")
        self.assertEqual(apply_patch(b"", patch), b"ababab")

    def test_empty_and_size_changes(self):
        for source, target in [(b"", b""), (b"abc", b""), (b"", b"abc"),
                               (b"abcd", b"ab"), (b"ab", b"abcdef"),
                               (b"same", b"same"), (b"ABCDEF", b"ABxDEy")]:
            with self.subTest(source=source, target=target):
                self.assertEqual(apply_patch(source, create_patch(source, target)), target)

    def test_metadata_and_multibyte_numbers(self):
        source = b"a" * 1024
        target = source[:500] + b"b" * 500 + b"tail"
        self.assertEqual(apply_patch(source, create_patch(source, target, b"m" * 300)), target)

    def test_deterministic_random_roundtrips(self):
        randomizer = random.Random(817)
        for _ in range(70):
            source = randomizer.randbytes(randomizer.randrange(300))
            target = bytearray(source)
            for _ in range(randomizer.randrange(10)):
                if target:
                    target[randomizer.randrange(len(target))] = randomizer.randrange(256)
            target.extend(randomizer.randbytes(randomizer.randrange(30)))
            if randomizer.randrange(2):
                del target[:randomizer.randrange(len(target) + 1)]
            self.assertEqual(apply_patch(source, create_patch(source, bytes(target))), bytes(target))

    def test_wrong_source_and_corruption(self):
        patch = create_patch(b"abc", b"xyz")
        with self.assertRaisesRegex(BpsError, "Source CRC32"):
            apply_patch(b"bad", patch)
        with self.assertRaisesRegex(BpsError, "Source size"):
            apply_patch(b"", patch)
        with self.assertRaisesRegex(BpsError, "patch CRC32"):
            apply_patch(b"abc", patch[:-1] + bytes([patch[-1] ^ 1]))
        with self.assertRaisesRegex(BpsError, "Target CRC32"):
            apply_patch(b"abc", replace_footer(patch, target_crc=0))

    def test_invalid_headers_and_truncations(self):
        patch = create_patch(b"abc", b"xyz")
        for cut in range(len(patch)):
            with self.subTest(cut=cut), self.assertRaises(BpsError):
                apply_patch(b"abc", patch[:cut])
        with self.assertRaises(BpsError):
            apply_patch(b"abc", b"IPS1" + patch[4:])

    def test_malformed_instructions(self):
        cases = [
            (b"a", b"ab", b"\x84", "SourceRead"),
            (b"a", b"a", b"\x82\x83", "SourceCopy"),  # negative one
            (b"a", b"a", b"\x82\x84", "SourceCopy"),  # past end
            (b"", b"a", b"\x83\x80", "TargetCopy"),  # unwritten
            (b"", b"a", b"\x85ab", "declared target"),
            (b"", b"ab", b"\x81a", "declared target"),  # too little
            (b"", b"ab", b"\x85a", "Truncated"),
            (b"", b"a", b"\x00" * 11, "64 bits"),
        ]
        for source, target, body, error in cases:
            with self.subTest(body=body), self.assertRaisesRegex(BpsError, error):
                apply_patch(source, fixture(source, target, body))

    def test_metadata_bounds(self):
        patch = bytearray(fixture(b"", b"", b""))
        patch[6] = 0x81  # Claim metadata that runs into the footer.
        patch[-4:] = struct.pack("<I", zlib.crc32(patch[:-4]))
        with self.assertRaisesRegex(BpsError, "Truncated"):
            apply_patch(b"", bytes(patch))

    def test_target_allocation_limit(self):
        # 128 MiB + 1, independently encoded using the spec's number algorithm.
        value, number = 128 * 1024 * 1024 + 1, bytearray()
        while True:
            low, value = value & 127, value >> 7
            if not value:
                number.append(low | 128)
                break
            number.append(low)
            value -= 1
        patch = b"BPS1\x80" + bytes(number) + b"\x80"
        patch += struct.pack("<II", 0, 0)
        patch += struct.pack("<I", zlib.crc32(patch))
        with self.assertRaisesRegex(BpsError, "128 MiB"):
            apply_patch(b"", patch)


if __name__ == "__main__":
    unittest.main()
