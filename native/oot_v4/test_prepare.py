"""Boundary tests for the real v4 source hooks and atlas-bank mapping."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import tempfile
import unittest

from ootfa.stream import compile_font_for_stream
from ootfa.stream_v3 import decode_stream

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('ootfa_v4_prepare_test', HERE / 'prepare.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


class PrepareTests(unittest.TestCase):
    def test_real_pinned_source_hooks_only_ntsc_nes_loader(self):
        path = prepare.ROOT / 'private/builds/restored-20261030/zelda-oot-reference/src/code/z_message.c'
        if not path.exists():
            self.skipTest('Private pinned pristine source unavailable')
        original = prepare._checked(path, prepare.MESSAGE_SHA)
        patched = prepare.edit_source(original)
        self.assertIn('#define MSG_BUF OotfaV4_Raw(font)', patched)
        self.assertEqual(patched.count('OotfaV4_LoadRaw(play,'), 2)
        self.assertIn('if (!OotfaV4_IsBoundMessage(play) && (B_80121220 != NULL)', patched)
        self.assertIn('sOotfaV4UsingExpandedRaw = false;', patched)
        self.assertIn('sOotfaV4LoadError = false;', patched)
        self.assertIn('OotfaV4_EndName(msgCtx, decodedBufPos)', patched)
        self.assertNotIn('OotfaV3', patched)
        # The whole PAL load branch, wide draw routine and font-wide macro
        # remain byte-identical; stock credits/JP DMA calls remain as well.
        start = original.index('        if (gSaveContext.language == LANGUAGE_ENG) {', original.index('Message_FindMessageNES(play, textId);'))
        end = original.index('    msgCtx->textBoxProperties =', start)
        self.assertIn(original[start:end], patched)
        start, end = original.index('void Message_DrawTextWide('), original.index('void Message_DrawText(')
        self.assertIn(original[start:end], patched)
        self.assertEqual(original.count('_jpn_message_data_staticSegmentRomStart + font->msgOffset'),
                         patched.count('_jpn_message_data_staticSegmentRomStart + font->msgOffset'))
        with self.assertRaises(ValueError):
            prepare.edit_source(original.replace('#define MSG_BUF (font->msgBuf)', '#define MSG_BUF changed'))

    def test_protected_and_public_destinations_rejected_before_output(self):
        source = prepare.ROOT / 'private/builds/restored-20261030/zelda-oot-reference'
        for output in (source, source / 'src', source.parent,
                       prepare.ROOT / 'private/builds/oot-v3-sample-20261030/foo',
                       prepare.ROOT / 'review/retail-source'):
            with self.subTest(output=output), self.assertRaises(ValueError):
                prepare.prepare(source, Path('missing'), [], output)

    def test_compact_offset_preserves_source_controls_and_changes_only_indices(self):
        tokens = []
        for row in range(4):
            if row:
                tokens.append({'type': 'control', 'name': 'NEWLINE'})
            tokens.append({'type': 'text', 'text': 'source'})
        tokens.append({'type': 'control', 'name': 'END'})
        entry, draft = {'id': '0x1234', 'source_tokens': tokens}, {'texts': ['سلام'] * 4}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            normal = compile_font_for_stream(prepare.ROOT / 'assets/fonts/Vazirmatn-Regular.ttf', root / 'normal', ['سلام'])
            compact = compile_font_for_stream(prepare.ROOT / 'assets/fonts/Vazirmatn-Regular.ttf', root / 'compact', ['سلام'], max_pixel_size=12)
            value, failures = prepare.compile_profile(entry, draft, normal, compact, normal['glyph_count'])
            self.assertEqual(value['profile'], 'compact')
            self.assertIn('normal', failures)
            records = decode_stream(bytes.fromhex(value['data_hex']))
            self.assertTrue(all(r['glyph_index'] >= normal['glyph_count'] for r in records if r['type'] == 'glyph'))
            expected = [t for t in tokens if t['type'] != 'text']
            self.assertEqual(prepare.source_controls(records), expected)
            self.assertEqual(len(value['report']['pages']), 1)
            self.assertEqual(entry['source_tokens'], tokens)


if __name__ == '__main__':
    unittest.main()
