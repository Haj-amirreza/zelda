import ctypes
import importlib.util
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest
from ootfa import player_name
from ootfa.rom import DMA_TABLE_OFFSET,FONT_DMA_INDEX,read_dma_table

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SOURCE=ROOT/'private/builds/restored-20261030/zelda-oot-reference'


def module(name):
    spec=importlib.util.spec_from_file_location('ootfa_name_v2_'+name,HERE/(name+'.py'))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result


class NameV2Tests(unittest.TestCase):
    def test_split_pixels_and_shared_file_select(self):
        generate=module('generate');prepare=module('prepare')
        with tempfile.TemporaryDirectory(prefix='name-v2-pixels-',dir=ROOT/'private') as directory:
            atlas=Path(directory)/'atlas';report=generate.generate(atlas)
            self.assertEqual((report['stock_prefix_bytes'],report['dma_atlas_offset'],report['texture_bytes'],
                              report['new_zero_padding_bytes'],report['new_font_bank_bytes']),
                             (17792,17792,24064,0,41856))
            self.assertNotIn('0x',(atlas/'metadata.inc').read_text())
            self.assertNotIn('gOotfaNameFileTextures',(HERE/'message.inc').read_text())
            self.assertIn('extern const unsigned long long gOotfaNameFileTextures[188][16]',
                          (atlas/'file_atlas.inc').read_text())
            hooks=prepare.install(SOURCE,Path(directory)/'hooks',atlas)
            choose=(Path(directory)/'hooks'/prepare.CHOOSE).read_text()
            nameset=(Path(directory)/'hooks'/prepare.NAMESET).read_text()
            self.assertEqual(choose.count('#define OOTFA_NAME_DEFINE_FILE_ATLAS'),1)
            self.assertNotIn('#define OOTFA_NAME_DEFINE_FILE_ATLAS',nameset)
            self.assertEqual(hooks['schema'],'ootfa-name-source-hooks-v2')
            self.assertIn('metadata.inc',' '.join(hooks['outputs']))

    def test_font_bank_source_and_final_rom_readback_guards(self):
        generator=module('generate');bank=module('font_bank')
        with tempfile.TemporaryDirectory(prefix='name-v2-font-',dir=ROOT/'private') as directory:
            atlas=Path(directory)/'atlas';generator.generate(atlas)
            report=bank.generate(SOURCE,atlas,Path(directory)/'font')
            raw=(Path(directory)/'font/expected-font-bank.bin').read_bytes()
            self.assertEqual(len(raw),41856)
            self.assertTrue(report['stock_prefix_preserved'])
            self.assertFalse(report['spec_changed'])
            base=bytearray((ROOT/'private/base-us-10.z64').read_bytes())
            old=read_dma_table(base)[FONT_DMA_INDEX];physical=len(base)
            base.extend(raw)
            struct.pack_into('>IIII',base,DMA_TABLE_OFFSET+FONT_DMA_INDEX*16,
                             old.vrom_start,old.vrom_start+len(raw),physical,0)
            checked=bank.verify_rom(bytes(base),atlas)
            self.assertTrue(checked['all188_dma_cells_byte_exact'])
            self.assertEqual(checked['atlas_offset'],17792)
            bad=base[:];bad[physical+17792+128]^=1
            with self.assertRaises(ValueError):bank.verify_rom(bytes(bad),atlas)
            bad=base[:];bad[physical]^=1
            with self.assertRaises(ValueError):bank.verify_rom(bytes(bad),atlas)
            bad=base[:];struct.pack_into('>I',bad,DMA_TABLE_OFFSET+FONT_DMA_INDEX*16+12,physical+len(raw))
            with self.assertRaisesRegex(ValueError,'compressed'):bank.verify_rom(bytes(bad),atlas)
            # A hardlinked clone must be rejected before any source write.
            fake_source=Path(directory)/'fake-source';source_file=fake_source/bank.FONT_SOURCE
            source_file.parent.mkdir(parents=True)
            source_file.write_bytes((SOURCE/bank.FONT_SOURCE).read_bytes())
            with tempfile.TemporaryDirectory(prefix='oot-v6a2-name-font-alias-',dir=ROOT/'private/builds') as target:
                target_file=Path(target)/bank.FONT_SOURCE;target_file.parent.mkdir(parents=True)
                os.link(source_file,target_file)
                with self.assertRaisesRegex(ValueError,'inode'):
                    bank.install(fake_source,Path(target),atlas,Path(directory)/'never-written')
                self.assertEqual(source_file.read_bytes(),(SOURCE/bank.FONT_SOURCE).read_bytes())

    def test_both_message_source_paths_consume_cache(self):
        adapter=module('message_adapter')
        pristine=(SOURCE/'src/code/z_message.c').read_text()
        v6=(ROOT/'private/ootfa-v6-fit-20261101-a1-generated/z_message.c').read_text()
        result=adapter.edit_source(v6,pristine)
        self.assertEqual(result.count('OotfaName_DecodeMessage(play, decodedBufPos, false, &charTexIdx)'),1)
        self.assertEqual(result.count('OotfaName_DecodeMessage(play, decodedBufPos, true, &charTexIdx)'),1)
        self.assertEqual(result.count('ootfaNameDrawResult = OotfaName_DrawMessage(play, i, charTexIdx, &gfx)'),2)
        self.assertEqual(result.count('    s32 ootfaNameDrawResult;'),2)
        self.assertEqual(result.count('OotfaV6_EndName(msgCtx, decodedBufPos)'),1)
        with self.assertRaises(ValueError):adapter.edit_source(result,pristine)
        with self.assertRaises(ValueError):adapter.edit_source(v6,pristine+'\n')

    def test_codec_and_per_glyph_dma_asan_oracle(self):
        generator=module('generate')
        with tempfile.TemporaryDirectory(prefix='name-v2-asan-',dir=ROOT/'private') as directory:
            atlas=Path(directory)/'atlas';generator.generate(atlas)
            for name in ('test_core','test_message'):
                binary=Path(directory)/name
                subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-Wno-unused-function','-pedantic',
                                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-g',
                                '-I'+str(atlas),str(HERE/(name+'.c')),'-o',str(binary)],
                               check=True,capture_output=True)
                args=[str(binary)]+([str(atlas/'atlas.i4')] if name=='test_message' else [])
                result=subprocess.run(args,check=True,capture_output=True,text=True)
                self.assertIn('passed',result.stdout)

    def test_c_python_shape_and_cursor_unchanged(self):
        class Glyph(ctypes.Structure):
            _fields_=[('code',ctypes.c_ushort),('logicalIndex',ctypes.c_ubyte),('advance',ctypes.c_ubyte),('x',ctypes.c_ushort)]
        class Run(ctypes.Structure):
            _fields_=[('count',ctypes.c_ubyte),('width',ctypes.c_ushort),('glyphs',Glyph*8)]
        with tempfile.TemporaryDirectory(prefix='name-v2-ffi-') as directory:
            source=Path(directory)/'ffi.c';library=Path(directory)/'ffi.so'
            source.write_text('#include "core.inc"\nint shape(const unsigned char* p,OotfaNameRun* r){return OotfaName_Shape(p,0,r);}\n'
                              'int cursor(const unsigned char* p,int c){return OotfaName_CursorX(p,0,c);}\n')
            subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-Wno-unused-function','-shared','-fPIC',
                            '-I'+str(HERE),str(source),'-o',str(library)],check=True,capture_output=True)
            c=ctypes.CDLL(str(library));c.shape.argtypes=[ctypes.c_char_p,ctypes.POINTER(Run)];c.cursor.argtypes=[ctypes.c_char_p,ctypes.c_int]
            rng=random.Random(4580)
            for _ in range(1000):
                ids=tuple(rng.randrange(1,103) for _ in range(rng.randrange(9)))
                raw=player_name.encode_ids(ids);expected=player_name.shape(raw);actual=Run()
                self.assertEqual(c.shape(raw,ctypes.byref(actual)),1)
                self.assertEqual([(g.code,g.logicalIndex,g.x,g.advance) for g in actual.glyphs[:actual.count]],
                                 [(g.code,g.logical_index,g.x,g.advance) for g in expected.glyphs])
                for i in range(len(ids)+1):self.assertEqual(c.cursor(raw,i),player_name.cursor_x(raw,i))


if __name__=='__main__':unittest.main()
