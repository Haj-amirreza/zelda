"""Version-bound addresses and optional bounded external fixture regressions."""
import ctypes
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('emulator_fixture', ROOT / 'scripts/emulator_fixture.py')
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)

MAP = '  0x8009cac8 Play_Main\n  0x8009a5c0 Play_Destroy\n  0x8012eed0 gSaveContext\n'


class FixtureConfigurationTests(unittest.TestCase):
    def test_exact_symbols_and_explicit_scene_window(self):
        config = fixture.configuration(MAP, window=(22000, 22200), source_scene=0x34, entrance=0xC9)
        self.assertIn('play_main 8009cac8\n', config)
        self.assertIn('scene 22000 22200 34 c9\n', config)
        self.assertNotIn('scene ', fixture.configuration(MAP))
        for value in (MAP + '0x8009cac8 Play_Main\n', MAP.replace('8012eed0', '80400000'),
                      MAP.replace('Play_Main', 'Missing'), MAP.replace('8009cac8', '8009cac9')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                fixture.configuration(value)

    def test_invalid_or_unbounded_scene_fixture_rejected(self):
        for kwargs in ({'entrance': 0xC9}, {'window': (0, 20), 'source_scene': 0x34, 'entrance': 0xC9},
                       {'window': (22, 20), 'source_scene': 0x34, 'entrance': 0xC9},
                       {'window': (1, 20), 'source_scene': 0x34, 'entrance': 0x614},
                       {'window': (1, 20), 'source_scene': 0x6E, 'entrance': 0xC9},
                       {'window': (True, 20), 'source_scene': 0x34, 'entrance': 0xC9}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                fixture.configuration(MAP, **kwargs)

    def test_public_or_existing_output_rejected_without_writing(self):
        with self.assertRaises(ValueError):
            fixture.prepare(Path('missing-map'), Path('missing-rom'), ROOT / 'review/fixture')
        with tempfile.TemporaryDirectory(dir=ROOT / 'private') as directory:
            with self.assertRaises(FileExistsError):
                fixture.prepare(Path('missing-map'), Path('missing-rom'), Path(directory))

    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_fixture_configuration_requires_debug_api_and_never_breaks_default_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            library, events = root / 'input.so', root / 'events.txt'
            subprocess.run(['cc', '-std=c99', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror',
                            str(ROOT / 'native/scripted_input.c'), '-o', str(library)], check=True)
            events.write_text('1 2 0080 0 0\n')
            plugin = ctypes.CDLL(str(library))
            with patch.dict(os.environ, {'OOTFA_INPUT_SCRIPT': str(events),
                                        'OOTFA_MEMORY_CONFIG': '/missing', 'OOTFA_MEMORY_TRACE': str(root/'trace')}):
                self.assertEqual(plugin.RomOpen(), 0)
            self.assertFalse((root / 'trace').exists())
            with patch.dict(os.environ, {'OOTFA_INPUT_SCRIPT': str(events)}):
                self.assertEqual(plugin.RomOpen(), 1)
            plugin.RomClosed()


if __name__ == '__main__':
    unittest.main()
