"""Seeded emulator runs must use isolated copies and detect source changes."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('ootfa_emulator_seed', ROOT / 'scripts/emulator_check.py')
emulator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(emulator)


class SeedSramTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.seed = self.directory / 'previous-version.sra'
        self.original = bytes(range(256)) * 128
        self.seed.write_bytes(self.original)
        self.saves = self.directory / 'new-run-saves'; self.saves.mkdir()
        self.rom = self.directory / 'new-version.z64'
        image = bytearray(0x1000)
        image[:4] = b'\x80\x37\x12\x40'
        image[0x20:0x34] = b'THE LEGEND OF ZELDA  '
        self.rom.write_bytes(image)

    def test_copies_to_rom_md5_name_and_source_stays_immutable(self):
        record = emulator.seed_sram_copy(self.seed, self.saves, self.rom)
        expected = 'THE LEGEND OF ZELDA-' + hashlib.md5(self.rom.read_bytes()).hexdigest()[:8].upper() + '.sra'
        self.assertEqual(record['copied_as'], expected)
        self.assertEqual((self.saves / expected).read_bytes(), self.original)
        (self.saves / expected).write_bytes(b'game may save only its isolated copy')
        emulator.verify_seed_preserved(record)
        self.assertEqual(self.seed.read_bytes(), self.original)

    def test_existing_copy_is_never_overwritten(self):
        record = emulator.seed_sram_copy(self.seed, self.saves, self.rom)
        target = self.saves / record['copied_as']; target.write_bytes(b'existing')
        with self.assertRaises(FileExistsError):
            emulator.seed_sram_copy(self.seed, self.saves, self.rom)
        self.assertEqual(target.read_bytes(), b'existing')

    def test_detects_modified_source_after_run(self):
        record = emulator.seed_sram_copy(self.seed, self.saves, self.rom)
        self.seed.write_bytes(b'changed externally')
        with self.assertRaisesRegex(RuntimeError, 'Original SRAM'):
            emulator.verify_seed_preserved(record)

    def test_invalid_size_symlink_title_and_byteorder_refuse(self):
        self.seed.write_bytes(b'truncated')
        with self.assertRaisesRegex(ValueError, '32768'):
            emulator.seed_sram_copy(self.seed, self.saves, self.rom)
        self.seed.write_bytes(self.original)
        link = self.directory / 'link.sra'; link.symlink_to(self.seed)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            emulator.seed_sram_copy(link, self.saves, self.rom)
        data = bytearray(self.rom.read_bytes()); data[0x20:0x34] = b'../../unsafe        '
        self.rom.write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'title'):
            emulator.seed_sram_copy(self.seed, self.saves, self.rom)
        self.rom.write_bytes(b'\x37\x80\x40\x12' + bytes(0x1000))
        with self.assertRaisesRegex(ValueError, 'z64'):
            emulator.seed_sram_copy(self.seed, self.saves, self.rom)
        self.assertEqual(list(self.saves.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
