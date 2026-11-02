import ctypes
import importlib.util
import json
from pathlib import Path
import random
import re
import subprocess
import tempfile
import unittest
from ootfa import player_name as name

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"


def module(filename):
    spec = importlib.util.spec_from_file_location("name_" + filename, HERE / (filename + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class NameSourceTests(unittest.TestCase):
    def test_pinned_hooks_and_fail_closed(self):
        prepare = module("prepare")
        for filename, editor in ((prepare.CHOOSE, prepare.edit_choose), (prepare.NAMESET, prepare.edit_nameset)):
            original = (SOURCE / filename).read_text()
            patched = editor(original)
            self.assertIn('ootfa_name/file_select.inc', patched)
            self.assertIn('OotfaName_IsTagged', patched)
            self.assertIn('fontBuf + this->fileNames', patched)
            self.assertIn('OotfaName_DrawFileName', patched)
            with self.assertRaisesRegex(ValueError, "differs"):
                editor(original + "\n")
        patched = prepare.edit_nameset((SOURCE / prepare.NAMESET).read_text())
        self.assertIn('OotfaName_HandleEntry(this);\n    } else\n    if', patched)
        self.assertIn('OotfaName_Navigate(this);\n        return;', patched)
        self.assertIn('newFileNameCharCount < 8', patched)
        with self.assertRaisesRegex(ValueError, 'fresh path'):
            prepare.install(SOURCE, ROOT / "native/persian_name_v1", Path("unused"))

    def test_atlas_exact_bytes_and_yeh_bearings(self):
        generate = module("generate")
        with tempfile.TemporaryDirectory(prefix="name-atlas-test-", dir=ROOT / "private") as directory:
            output = Path(directory) / "generated"
            manifest = generate.generate(output)
            self.assertEqual(manifest['font_size'], 12)
            self.assertEqual(manifest['baseline'], 11)
            self.assertLess(manifest['texture_bytes'], 32768)
            source = (output / 'atlas.inc').read_text()
            atlas_block = source.split('sOotfaNameTextures')[1].split('};', 1)[0]
            words = re.findall(r'0x([0-9A-F]{16})ULL', atlas_block)
            self.assertEqual(b''.join(int(word, 16).to_bytes(8, 'big') for word in words),
                             (output / 'atlas.i4').read_bytes())
            yeh = [g for g in manifest['glyphs'] if g['id'] == 33]
            self.assertEqual([ord(g['visual']) for g in yeh], [0xFBFC, 0xFBFD, 0xFBFE, 0xFBFF])
            self.assertEqual(yeh[2]['origin_x'], 2)
            self.assertEqual(yeh[3]['origin_x'], 1)
            self.assertEqual(len({g['texture'] for g in yeh}), 4)
            self.assertIn('sOotfaNameSpaceKey', source)
            self.assertIn('sOotfaNameZwnjKey', source)
            with self.assertRaisesRegex(ValueError, 'overwrite'):
                generate.generate(output)

    def test_native_sanitizers(self):
        with tempfile.TemporaryDirectory(prefix='ootfa-name-c-') as directory:
            binary = Path(directory) / 'test'
            subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-pedantic',
                            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-g',
                            str(HERE/'test_core.c'),'-o',str(binary)], check=True, capture_output=True)
            result = subprocess.run([str(binary)], check=True, capture_output=True, text=True)
            self.assertIn('10000 roundtrips', result.stdout)

    def test_message_hooks_pin_both_stock_branches(self):
        adapter = module('message_adapter')
        pristine = (SOURCE/'src/code/z_message.c').read_text()
        v6 = (ROOT/'private/ootfa-v6-fit-20261101-a1-generated/z_message.c').read_text()
        patched = adapter.edit_source(v6,pristine)
        self.assertEqual(patched.count('OotfaName_DecodeMessage(play, decodedBufPos,'),2)
        self.assertEqual(patched.count('OotfaName_DrawMessage(play, i, &gfx)'),2)
        self.assertEqual(patched.count('OotfaName_BeginMessageDraw();'),2)
        self.assertEqual(patched.count('OotfaName_BeginMessageDecode();'),1)
        self.assertEqual(patched.count('OotfaV6_EndName(msgCtx, decodedBufPos)'),1)
        self.assertIn('decodedBufPos += ootfaNameCount - 1;',patched)
        self.assertIn('#include "ootfa_name/message.inc"',patched)
        with self.assertRaisesRegex(ValueError,'pristine'):
            adapter.edit_source(v6,pristine+'\n')
        with self.assertRaises(ValueError):
            adapter.edit_source(patched,pristine)

    def test_message_runtime_sanitizers_and_extent_proof(self):
        generate = module('generate')
        with tempfile.TemporaryDirectory(prefix='name-message-test-',dir=ROOT/'private') as directory:
            generated = Path(directory)/'atlas'
            manifest = generate.generate(generated)
            binary = Path(directory)/'test-message'
            subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-Wno-unused-function','-pedantic',
                            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-g',
                            '-I'+str(generated),str(HERE/'test_message.c'),'-o',str(binary)],
                           check=True,capture_output=True)
            result = subprocess.run([str(binary)],check=True,capture_output=True,text=True)
            self.assertIn('zero cache',result.stdout)
            # Exact dynamic program over all103 IDs and8positions. A letter's
            # contextual advance depends only on prior joining capability and
            # the next ID. This proves every name, not just sampled strings.
            advances = manifest['advances']
            states = {(0,id_):0 for id_ in range(1,103)}
            for _ in range(7):
                following = {}
                for (prior_after,id_),cost in states.items():
                    for next_id in range(1,103):
                        before = bool(prior_after and name.joining(id_)&1)
                        after = bool(name.joining(id_)&2 and name.joining(next_id)&1)
                        form = int(before)+2*int(after)
                        key = (bool(name.joining(id_)&2),next_id)
                        following[key] = max(following.get(key,0),cost+advances[id_][form])
                states = following
            maximum = max(cost+advances[id_][int(bool(prior and name.joining(id_)&1))]
                          for (prior,id_),cost in states.items())
            self.assertEqual(maximum,108)
            self.assertLessEqual(max(g['ink'][2]-g['origin_x']-g['advance'] for g in manifest['glyphs']),1)
            self.assertLessEqual(max(g['origin_x'] for g in manifest['glyphs']),2)
            self.assertEqual(max(g['ink'][3] for g in manifest['glyphs']),16)
            self.assertEqual((maximum+4)*75//100,84)
            self.assertLessEqual(maximum+4,120)

    def test_c_python_contract_parity(self):
        class Glyph(ctypes.Structure):
            _fields_ = [('code',ctypes.c_ushort),('logicalIndex',ctypes.c_ubyte),
                        ('advance',ctypes.c_ubyte),('x',ctypes.c_ushort)]
        class Run(ctypes.Structure):
            _fields_ = [('count',ctypes.c_ubyte),('width',ctypes.c_ushort),('glyphs',Glyph*8)]
        with tempfile.TemporaryDirectory(prefix='ootfa-name-ffi-') as directory:
            source = Path(directory) / 'ffi.c'
            source.write_text('#include "core.inc"\n'
                              'int name_shape(const unsigned char* raw, OotfaNameRun* out) { return OotfaName_Shape(raw,0,out); }\n'
                              'int name_cursor(const unsigned char* raw, int cursor) { return OotfaName_CursorX(raw,0,cursor); }\n'
                              'int name_join(int id) { return OotfaName_Joining(id); }\n')
            library = Path(directory) / 'ffi.so'
            subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-Wno-unused-function',
                            '-fPIC','-shared','-I'+str(HERE),str(source),'-o',str(library)],
                           check=True, capture_output=True)
            native = ctypes.CDLL(str(library))
            native.name_shape.argtypes = [ctypes.c_char_p,ctypes.POINTER(Run)]
            native.name_join.argtypes = [ctypes.c_int]
            native.name_cursor.argtypes = [ctypes.c_char_p,ctypes.c_int]
            for id_ in range(1, 103):
                self.assertEqual(native.name_join(id_), name.joining(id_))
            rng = random.Random(1813)
            for _ in range(3000):
                ids = tuple(rng.randrange(1,103) for _ in range(rng.randrange(9)))
                raw = name.encode_ids(ids)
                expected, actual = name.shape(raw), Run()
                self.assertEqual(native.name_shape(raw,ctypes.byref(actual)),1)
                self.assertEqual((actual.count,actual.width),(expected.count,expected.width))
                self.assertEqual([(g.code,g.logicalIndex,g.x,g.advance) for g in actual.glyphs[:actual.count]],
                                 [(g.code,g.logical_index,g.x,g.advance) for g in expected.glyphs])
                for cursor in range(len(ids) + 1):
                    self.assertEqual(native.name_cursor(raw,cursor), name.cursor_x(raw,cursor))


if __name__ == '__main__':
    unittest.main()
