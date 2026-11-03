"""Boundary tests for the real v5 source hooks and atlas-bank mapping."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import tempfile
import unittest

from ootfa.stream import compile_font_for_stream
from ootfa.stream_v3 import decode_stream

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('ootfa_v6_prepare_test', HERE / 'prepare.py')
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


class PrepareTests(unittest.TestCase):
    def test_only_pinned_duplicate_blank_line_reflows_without_changing_events(self):
        import json
        path = prepare.ROOT / 'private/messages-catalog.json'
        if not path.exists():
            self.skipTest('Private pinned catalog unavailable')
        entry = next(e for e in json.loads(path.read_text())['entries'] if e['id'] == '0x507B')
        original = deepcopy(entry)
        tokens, policy = prepare.layout_tokens(entry)
        self.assertEqual(entry, original)
        self.assertEqual(len(tokens), len(entry['source_tokens']) - 1)
        self.assertEqual(tokens, entry['source_tokens'][:4] + entry['source_tokens'][5:])
        self.assertEqual([t for t in tokens if t.get('name') != 'NEWLINE'],
                         [t for t in entry['source_tokens'] if t.get('name') != 'NEWLINE'])
        self.assertEqual(policy['removed_source_token_indices'], [4])
        damaged = deepcopy(entry)
        damaged['source_tokens'][3] = {'type': 'control', 'name': 'BOX_BREAK'}
        with self.assertRaises(ValueError):
            prepare.layout_tokens(damaged)

    def test_normal_stock_choice_handler_unchanged_and_hooks_after_calls(self):
        path = prepare.ROOT / 'private/builds/restored-20261030/zelda-oot-reference/src/code/z_message.c'
        if not path.exists():
            self.skipTest('Private pinned pristine source unavailable')
        original = prepare._checked(path, prepare.MESSAGE_SHA)
        patched = prepare.edit_source(original)
        start, end = original.index('void Message_HandleChoiceSelection('), original.index('void Message_DrawTextChar(')
        self.assertIn(original[start:end], patched)
        for stock, count in ((1, 2), (2, 3)):
            self.assertIn(f'Message_HandleChoiceSelection(play, {stock});\n'
                          f'                        OotfaV6_ChoiceCursor(play, {count});', patched)

    def test_pixel_dedup_retains_normal_indices_and_exact_compact_cells(self):
        font = {'glyph_count': 2, 'glyphs': [{'index': 0}, {'index': 1}]}
        a, b, c = bytes([1]) * 128, bytes([2]) * 128, bytes([3]) * 128
        atlas, mapping = prepare.combine_atlases(font, font, a+b, b+c)
        self.assertEqual(atlas, a+b+c)
        self.assertEqual(mapping, {0: 1, 1: 2})
        for index, cell in enumerate((b, c)):
            self.assertEqual(atlas[mapping[index]*128:(mapping[index]+1)*128], cell)
        with self.assertRaises(ValueError):
            prepare.combine_atlases(font, font, a+b, c)
        with self.assertRaises(ValueError):
            prepare.combine_atlases(font, {'glyph_count': 2, 'glyphs': [{'index': 0}, {'index': 0}]}, a+b, b+c)

    def test_choice_page_offset_counts_atomic_operands_not_opcode_like_bytes(self):
        records = [
            {'type': 'glyph', 'glyph_index': 0x0403, 'x': 0, 'y': 0},
            {'type': 'control', 'name': 'SFX', 'args_hex': '040c'},
            {'type': 'control', 'name': 'BOX_BREAK'},
            {'type': 'control', 'name': 'COLOR', 'args_hex': '04'},
            {'type': 'glyph', 'glyph_index': 0, 'x': 0, 'y': 0},
            {'type': 'control', 'name': 'BOX_BREAK_DELAYED', 'args_hex': '03'},
            {'type': 'control', 'name': 'TWO_CHOICE'},
            {'type': 'glyph', 'glyph_index': 0, 'x': 0, 'y': 0},
            {'type': 'control', 'name': 'END'},
        ]
        value = {'records': records, 'data_hex': prepare.encode_stream(records).hex(),
                 'report': {'pages': [{}, {}, {'choice': {'count': 2, 'cursor_x': 228, 'cursor_y': [29, 44]}}]}}
        self.assertEqual(prepare.choice_metadata('0x1234', value),
                         [{'id': '0x1234', 'raw_start': 20, 'count': 2, 'x': 228, 'y': [29, 44]}])
        value['report']['pages'][-1]['choice']['cursor_y'] = [30, 49]
        with self.assertRaises(ValueError):
            prepare.choice_metadata('0x1234', value)

    def test_real_pinned_source_hooks_only_ntsc_nes_loader(self):
        path = prepare.ROOT / 'private/builds/restored-20261030/zelda-oot-reference/src/code/z_message.c'
        if not path.exists():
            self.skipTest('Private pinned pristine source unavailable')
        original = prepare._checked(path, prepare.MESSAGE_SHA)
        patched = prepare.edit_source(original)
        self.assertIn('#define MSG_BUF OotfaV6_Raw(font)', patched)
        self.assertEqual(patched.count('OotfaV6_LoadRaw(play,'), 2)
        self.assertIn('if (!OotfaV6_IsBoundMessage(play) && (B_80121220 != NULL)', patched)
        self.assertIn('sOotfaV6UsingExpandedRaw = false;', patched)
        self.assertIn('sOotfaV6LoadError = false;', patched)
        self.assertIn('OotfaV6_EndName(msgCtx, decodedBufPos)', patched)
        self.assertNotIn('OotfaV3', patched)
        # The whole PAL load branch, wide draw routine and font-wide macro
        # remain byte-identical; stock credits/JP DMA calls remain as well.
        start = original.index('        if (gSaveContext.language == LANGUAGE_ENG) {', original.index('Message_FindMessageNES(play, textId);'))
        end = original.index('    msgCtx->textBoxProperties =', start)
        self.assertIn(original[start:end], patched)
        start, end = original.index('void Message_DrawTextWide('), original.index('void Message_DrawText(')
        # v6 deliberately adds tagged-name dispatch to the wide draw routine;
        # its original stock switch remains, and every wide/raw DMA is retained.
        self.assertTrue('ootfaNameDrawResult = OotfaName_DrawMessage(play, i, charTexIdx, &gfx);' in patched[start:])
        self.assertEqual(patched.count('OotfaName_DrawMessage(play, i, charTexIdx, &gfx)'), 2)
        self.assertEqual(patched.count('decodedBufPos, false, &charTexIdx)'), 1)
        self.assertEqual(patched.count('decodedBufPos, true, &charTexIdx)'), 1)
        self.assertEqual(patched.count('OotfaName_DecodeMessage(play, decodedBufPos,'), 2)
        self.assertIn('#include "ootfa_name/message.inc"', patched)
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
            value, failures = prepare.compile_profile(entry, draft, normal, compact, {g['index']: g['index'] + normal['glyph_count'] for g in compact['glyphs']})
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
