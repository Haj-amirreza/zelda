"""Version-bound addresses and optional bounded external fixture regressions."""
import ctypes
import importlib.util
import os
import json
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

    def test_player_placement_is_explicit_bounded_and_finite(self):
        valid = {'window': (5400, 5450), 'scene': 0x26, 'xyz': (1, 0, 80), 'yaw': 0}
        self.assertIn('position 5400 5450 26 1 0 80 0\n', fixture.configuration(MAP, placement=valid))
        for bad in ({'xyz': (float('nan'), 0, 0)}, {'xyz': (1, 0, float('inf'))},
                    {'xyz': (32769, 0, 0)}, {'yaw': 65536}, {'window': (20, 1)},
                    {'scene': True}, {'xyz': (0, 1)}, {'window': (0, 1)}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fixture.configuration(MAP, placement={**valid, **bad})

    @unittest.skipUnless(shutil.which('cc'), 'C compiler required')
    def test_live_player_scene_and_mode_guards_before_one_time_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, core, library = root / 'core.c', root / 'core.so', root / 'input.so'
            source.write_text('''#include <stdint.h>
#include <stddef.h>
static uint8_t ram[0x400000];
static void (*callback)(unsigned);
static unsigned writes;
uint8_t DebugMemRead8(uint32_t a) { return ram[a & 0x3fffff]; }
uint16_t DebugMemRead16(uint32_t a) { return (DebugMemRead8(a)<<8)|DebugMemRead8(a+1); }
uint32_t DebugMemRead32(uint32_t a) { return ((uint32_t)DebugMemRead16(a)<<16)|DebugMemRead16(a+2); }
void MockSet8(uint32_t a,uint8_t v) { ram[a & 0x3fffff]=v; }
void MockSet16(uint32_t a,uint16_t v) { MockSet8(a,v>>8);MockSet8(a+1,v); }
void MockSet32(uint32_t a,uint32_t v) { MockSet16(a,v>>16);MockSet16(a+2,v); }
void DebugMemWrite8(uint32_t a,uint8_t v) { ++writes;MockSet8(a,v); }
void DebugMemWrite16(uint32_t a,uint16_t v) { ++writes;MockSet16(a,v); }
void DebugMemWrite32(uint32_t a,uint32_t v) { ++writes;MockSet32(a,v); }
int CoreDoCommand(int command,int arg,void* value) {
    (void)arg;if(command==15) callback=(void(*)(unsigned))value;return 0;
}
void MockFrame(unsigned f) { if(callback) callback(f); }
unsigned MockWrites(void) { return writes; }
''')
            for src, target in ((source, core), (ROOT / 'native/scripted_input.c', library)):
                subprocess.run(['cc', '-std=c99', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror',
                                str(src), '-o', str(target)], check=True)
            mock, plugin = ctypes.CDLL(str(core)), ctypes.CDLL(str(library))
            plugin.PluginStartup.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
            self.assertEqual(plugin.PluginStartup(ctypes.c_void_p(mock._handle), None, None), 0)
            for name in ('MockSet32', 'MockSet16', 'MockSet8'):
                getattr(mock, name).argtypes = [ctypes.c_uint32, ctypes.c_uint32]
            mock.DebugMemRead32.argtypes = [ctypes.c_uint32]
            mock.DebugMemRead32.restype = ctypes.c_uint32
            mock.DebugMemRead16.argtypes = [ctypes.c_uint32]
            mock.DebugMemRead16.restype = ctypes.c_uint16
            play, player = 0x80200000, 0x80220000
            mock.MockSet32(play + 4, 0x8009CAC8)
            mock.MockSet32(play + 8, 0x8009A5C0)
            mock.MockSet32(play + 0x98, 1)
            mock.MockSet32(play + 0x1C44, player)
            mock.MockSet16(play + 0xA4, 0x34)  # Wrong scene refuses.
            events, config, trace = root/'events', root/'config', root/'trace'
            events.write_text('1 2 0080 0 0\n')
            config.write_text(fixture.configuration(MAP, placement={
                'window': (120, 160), 'scene': 0x26, 'xyz': (1, 0, 80), 'yaw': 0x1234},
                second_placement={'window': (180, 200), 'scene': 0x26, 'room': 2,
                                  'xyz': (10, 20, 30), 'yaw': 0}))
            with patch.dict(os.environ, {'OOTFA_INPUT_SCRIPT': str(events), 'OOTFA_FRAME_SHOTS': '300',
                                        'OOTFA_MEMORY_CONFIG': str(config), 'OOTFA_MEMORY_TRACE': str(trace)}):
                self.assertEqual(plugin.RomOpen(), 1)
                mock.MockFrame(120)
                self.assertEqual(mock.MockWrites(), 0)
                mock.MockSet16(play + 0xA4, 0x26)
                mock.MockSet8(play + 0x20D8 + 0xE304, 53)  # Active message refuses.
                mock.MockFrame(121)
                self.assertEqual(mock.MockWrites(), 0)
                mock.MockSet8(play + 0x20D8 + 0xE304, 0)
                mock.MockFrame(122)
                self.assertEqual(mock.MockWrites(), 17)
                self.assertEqual(mock.DebugMemRead32(player + 0x24), 0x3F800000)
                self.assertEqual(mock.DebugMemRead32(player + 0x2C), 0x42A00000)
                self.assertEqual(mock.DebugMemRead32(player + 0x100), 0x3F800000)
                self.assertEqual(mock.DebugMemRead32(player + 0x08), 0x3F800000)
                self.assertEqual(mock.DebugMemRead32(player + 0x10), 0x42A00000)
                self.assertEqual(mock.DebugMemRead32(player + 0x828), 0)
                self.assertEqual(mock.DebugMemRead16(player + 0x82C), 0x1234)
                mock.MockFrame(123)
                self.assertEqual(mock.MockWrites(), 17)  # One-time, not a continuous lock.
                mock.MockFrame(180)  # Wrong room cannot teleport to absent actors.
                self.assertEqual(mock.MockWrites(), 17)
                mock.MockSet8(play + 0x11CBC, 2)
                mock.MockSet8(play + 0x11CED, 1)  # Requested room still loading.
                mock.MockFrame(181)
                self.assertEqual(mock.MockWrites(), 17)
                mock.MockSet8(play + 0x11CED, 0)
                mock.MockFrame(182)
                self.assertEqual(mock.MockWrites(), 34)
                self.assertEqual(mock.DebugMemRead32(player + 0x24), 0x41200000)
                self.assertEqual(mock.DebugMemRead32(player + 0x08), 0x41200000)
                mock.MockFrame(183)
                self.assertEqual(mock.MockWrites(), 34)
                plugin.RomClosed()
            records = [json.loads(line) for line in trace.read_text().splitlines()]
            injection = [r for r in records if r['kind'] == 'injected_player_position']
            self.assertEqual(len(injection), 2)
            self.assertEqual(injection[0]['frame'], 122)
            self.assertEqual(injection[1]['frame'], 182)
            self.assertEqual(injection[1]['room'], 2)

    def test_second_placement_requires_later_window_and_explicit_room(self):
        first = {'window': (120, 160), 'scene': 0x55, 'xyz': (1, 2, 3), 'yaw': 0}
        second = {'window': (180, 220), 'scene': 0x55, 'room': 2,
                  'xyz': (-232, 178, 2205), 'yaw': 0}
        self.assertIn('position2 180 220 55 2 -232 178 2205 0\n',
                      fixture.configuration(MAP, placement=first, second_placement=second))
        with self.assertRaises(ValueError):
            fixture.configuration(MAP, second_placement=second)
        for patch in ({'room': None}, {'room': True}, {'room': -1}, {'room': 64},
                      {'window': (150, 220)}, {'xyz': (0, float('nan'), 0)}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                fixture.configuration(MAP, placement=first, second_placement={**second, **patch})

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
