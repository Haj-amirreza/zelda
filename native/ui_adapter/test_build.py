"""Host checks for exact UI bytes and mutation boundaries; no game data needed."""
from pathlib import Path
import hashlib
import tempfile
import unittest

from build import checked_file, inc_bytes, verify_title_data


class BuildChecks(unittest.TestCase):
    def test_stock_converter_literal_endianness_and_reject_partial_parse(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'texture.inc.c'
            path.write_text('0xFF11FF22FF33FF44, 0x0055006600770088,\n')
            self.assertEqual(inc_bytes(path), bytes.fromhex('ff11ff22ff33ff440055006600770088'))
            path.write_text('0xFF11FF22FF33FF44, unparsed_failure\n')
            with self.assertRaisesRegex(ValueError, 'syntax'):
                inc_bytes(path)

    def test_exact_rom_bytes_and_unchanged_unselected_ranges(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'label.ia8'
            path.write_bytes(b'new UI!!')
            plan = [{'offset': 8, 'bytes': 8, 'binary_path': str(path), 'id': 'test', 'symbol': 'testTex',
                     'binary_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}]
            original = bytes(32)
            actual = bytes(8) + path.read_bytes() + bytes(16)
            self.assertTrue(verify_title_data(actual, original, plan)[0]['matches_exported_ia'])
            altered = bytearray(actual)
            altered[9] ^= 1
            with self.assertRaisesRegex(ValueError, 'does not match exported'):
                verify_title_data(bytes(altered), original, plan)
            altered = bytearray(actual)
            altered[1] = 1
            with self.assertRaisesRegex(ValueError, 'Unselected'):
                verify_title_data(bytes(altered), original, plan)
            with self.assertRaisesRegex(ValueError, 'overlaps'):
                verify_title_data(actual, original, plan + plan)

    def test_generated_path_cannot_escape_or_follow_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            path = directory / 'label.ia8'
            path.write_bytes(b'generated')
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(checked_file(directory, 'label.ia8', digest), path)
            with self.assertRaisesRegex(ValueError, 'filename'):
                checked_file(directory, '../label.ia8', digest)
            (directory / 'alias.ia8').symlink_to(path)
            with self.assertRaisesRegex(ValueError, 'linked'):
                checked_file(directory, 'alias.ia8', digest)


if __name__ == '__main__':
    unittest.main()
