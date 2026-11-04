"""Independent acceptance contracts for versioned cluster authoring.

Native HarfBuzz supplies outline/GPOS evidence independently of presentation-
form selection. This is a host contract test, not N64/device acceptance.
"""
import ctypes as C
import importlib
import json
import os
from pathlib import Path
import tempfile
import unicodedata
import unittest

from PIL import Image, ImageDraw, ImageFont
from ootfa.font import pack_i4, unpack_i4
from ootfa import shaping_v2, font_profile_v2, stream_v4
from test_shaping_v2 import HarfBuzzOracle, _Feature

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'assets/fonts/Vazirmatn-Regular.ttf'
FEATURES = ['-liga', '-rlig', '-calt', '-clig']
MARKED = ['بیشهٔ', 'حتماً', 'پُر', 'کَندن', 'تارتنِ', 'بکَب', 'بیِب', 'ببُب']
BASE_MARKS = ('هٔ', 'اً', 'نِ', 'هِ', 'رِ', 'یِ', 'کِ', 'کَ', 'دِ', 'لِ', 'پُ',
              'سِ', 'اِ', 'سُ', 'بُ', 'ضِ', 'شِ', 'گِ', 'مِ', 'کُ', 'اَ', 'تِ')


class _Position(C.Structure):
    _fields_ = [(n, C.c_int32) for n in ('x_advance', 'y_advance', 'x_offset', 'y_offset', 'var')]


class PositionedOracle(HarfBuzzOracle):
    """Extend the existing native outline oracle with actual HB GPOS values."""
    def __init__(self):
        super().__init__()
        self.hb.hb_buffer_get_glyph_positions.restype = C.POINTER(_Position)
        self.hb.hb_buffer_get_glyph_positions.argtypes = [C.c_void_p, C.POINTER(C.c_uint)]

    def positioned(self, text):
        hb = self.hb
        buffer = hb.hb_buffer_create()
        try:
            points = (C.c_uint32 * len(text))(*map(ord, text))
            hb.hb_buffer_add_codepoints(buffer, points, len(text), 0, len(text))
            hb.hb_buffer_guess_segment_properties(buffer)
            hb.hb_buffer_set_language(buffer, hb.hb_language_from_string(b'fa', -1))
            features = (_Feature * 4)()
            for feature, value in zip(features, (b'liga=0', b'rlig=0', b'calt=0', b'clig=0')):
                self.assert_feature(hb.hb_feature_from_string(value, -1, C.byref(feature)))
            hb.hb_shape(self.font, buffer, features, len(features))
            count = C.c_uint()
            info = hb.hb_buffer_get_glyph_infos(buffer, C.byref(count))
            pos = hb.hb_buffer_get_glyph_positions(buffer, C.byref(count))
            groups = {}
            for i in range(count.value):
                if text[info[i].cluster] in shaping_v2.JOINERS:
                    continue
                groups.setdefault(info[i].cluster, []).append((
                    self.signature(info[i].codepoint), pos[i].x_advance,
                    pos[i].y_advance, pos[i].x_offset, pos[i].y_offset))
            return groups
        finally:
            hb.hb_buffer_destroy(buffer)


def control(name, args=None):
    value = {'type': 'control', 'name': name}
    if args is not None:
        value['args_hex'] = args
    return value


def text(value):
    return {'type': 'text', 'text': value}


def clusters_of(logical):
    """Independent Unicode mark attachment reference; no bidi/shaping calls."""
    groups = []
    for index, char in enumerate(logical):
        if unicodedata.category(char).startswith('M'):
            if not groups or groups[-1][1][-1] in shaping_v2.JOINERS or groups[-1][1][0].isspace():
                raise ValueError('orphan mark')
            groups[-1] = (groups[-1][0], groups[-1][1] + char)
        else:
            groups.append((index, char))
    return [(index, value) for index, value in groups if value not in shaping_v2.JOINERS]


class IndependentClusterContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shape = importlib.import_module('ootfa.shaping_v3')
        cls.profile = importlib.import_module('ootfa.font_profile_v3')
        cls.stream = importlib.import_module('ootfa.stream_v5')
        cls.temp = tempfile.TemporaryDirectory()
        cls.directory = Path(cls.temp.name)
        cls.font = cls.profile.compile_font_for_stream(FONT, cls.directory / 'marked', [*MARKED,*BASE_MARKS],
                                                       max_pixel_size=12)
        cls.atlas = (cls.directory / 'marked/glyphs.i4').read_bytes()
        cls.by_char = {g['character']: g for g in cls.font['glyphs']}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_contextual_composite_outlines_and_gpos_match_logical_harfbuzz(self):
        oracle = PositionedOracle()
        try:
            for base_mark in BASE_MARKS:
                for word in (base_mark, 'ب' + base_mark, base_mark + 'ب', 'ب' + base_mark + 'ب'):
                    logical = self.shape.normalize_persian(word)
                    shaped = self.shape.logical_glyphs(logical)
                    expected = oracle.positioned(logical)
                    for glyph in shaped:
                        if len(glyph.character) > 1:
                            with self.subTest(word=word, key=glyph.character):
                                entry = self.by_char[glyph.character]
                                self.assertEqual(oracle.positioned(entry.get('raster_source',glyph.character))[0],
                                                 expected[glyph.source_index])
        finally:
            oracle.close()

    def test_whole_clusters_reorder_with_dense_reveal_and_original_spans(self):
        for line in (*MARKED, 'بیشهٔ ABC 123 (بُ) می\u200cروم', 'بُ\u200dب'):
            logical = self.shape.normalize_persian(line)
            expected = clusters_of(logical)
            glyphs = self.shape.logical_glyphs(line)
            self.assertEqual([g.source_index for g in glyphs], [index for index, _ in expected])
            self.assertEqual([g.reveal_order for g in glyphs], list(range(len(expected))))
            pairs = self.shape.visual_glyphs(line)
            self.assertEqual(sorted(index for _, index in pairs), list(range(len(expected))))
            self.assertTrue(all(not unicodedata.category(key[0]).startswith('M') for key, _ in pairs))
            self.assertIn('ABC 123', ''.join(k for k, _ in pairs)) if 'ABC' in line else None
            for glyph, (_, cluster) in zip(glyphs, expected):
                self.assertEqual(glyph.character[1:], cluster[1:])

    def test_composable_forms_use_correct_outlines_or_are_explicitly_refused(self):
        oracle = PositionedOracle()
        try:
            for word in ('بآب','بأب','بإب','بإٓب','بإٔب','بؤب'):
                try:
                    shaped = self.shape.logical_glyphs(word)
                except ValueError:
                    continue  # Explicitly unsupported combinations are fail-closed.
                font = self.profile.compile_font_for_stream(FONT, self.directory / 'composable',
                                                            [word],max_pixel_size=12)
                indexed = {g['character']:g for g in font['glyphs']}
                expected = oracle.positioned(word)
                for glyph in shaped:
                    if len(glyph.character)>1:
                        entry = indexed[glyph.character]
                        with self.subTest(word=word):
                            self.assertEqual(oracle.positioned(entry.get('raster_source',glyph.character))[0],
                                             expected[glyph.source_index])
        finally:
            oracle.close()

    def test_no_mark_old_forms_atlas_indices_pixels_and_stream_bytes(self):
        lines = ['سلام 123 ABC', 'می\u200cروم', 'ب (Link 12) ی', 'بیب']
        for line in lines:
            self.assertEqual(self.shape.visual_glyphs(line), shaping_v2.visual_glyphs(line))
        olddir, newdir = self.directory / 'old', self.directory / 'unmarked'
        old = font_profile_v2.compile_font_for_stream(FONT, olddir, lines, max_pixel_size=12)
        new = self.profile.compile_font_for_stream(FONT, newdir, lines, max_pixel_size=12)
        fields = ('character', 'index', 'offset', 'advance', 'texture_shift_x', 'ink_bbox')
        self.assertEqual([{k:g[k] for k in fields} for g in old['glyphs']],
                         [{k:g[k] for k in fields} for g in new['glyphs']])
        self.assertEqual((olddir / 'glyphs.i4').read_bytes(), (newdir / 'glyphs.i4').read_bytes())
        source = [text('a'), control('COLOR', '41'), text('b'), control('COLOR', '40'),
                  text('c'), control('END')]
        translated = ['ب', 'ی', 'ب']
        self.assertEqual(stream_v4.compile_stream(source, translated, old).data,
                         self.stream.compile_stream(source, translated, new).data)

    def test_composites_have_exact_raqm_pixels_and_mark_attachment(self):
        font = ImageFont.truetype(str(FONT), self.font['pixel_size'], layout_engine=ImageFont.Layout.RAQM)
        altered_attachment = False
        for key, glyph in self.by_char.items():
            if len(key) < 2:
                continue
            source = glyph.get('raster_source',key)
            image = Image.new('L', (16,16))
            ImageDraw.Draw(image).text((glyph['texture_shift_x'], self.font['baseline'] + glyph.get('texture_shift_y', 0)), source,
                font=font, fill=255, anchor='ls', direction='rtl', language='fa', features=FEATURES)
            raw = pack_i4(image)
            levels = [round(15 * (n/15) ** self.font['coverage_gamma']) for n in range(16)]
            expected = bytes((levels[b >> 4] << 4) | levels[b & 15] for b in raw)
            actual = self.atlas[glyph['offset']:glyph['offset'] + 128]
            self.assertEqual(actual, expected, key)
            self.assertEqual(list(unpack_i4(actual).getbbox()), glyph['ink_bbox'], key)
            wide = Image.new('L', (80,80))
            ImageDraw.Draw(wide).text((32 + glyph['texture_shift_x'], 32 + self.font['baseline'] + glyph.get('texture_shift_y', 0)), source,
                font=font, fill=255, anchor='ls', direction='rtl', language='fa', features=FEATURES)
            box = wide.getbbox()
            self.assertTrue(32 <= box[0] <= box[2] <= 48 and 32 <= box[1] <= box[3] <= 48, key)
            disabled = Image.new('L', (16,16))
            ImageDraw.Draw(disabled).text((glyph['texture_shift_x'], self.font['baseline'] + glyph.get('texture_shift_y', 0)), source,
                font=font, fill=255, anchor='ls', direction='rtl', language='fa',
                features=[*FEATURES, '-mark', '-mkmk'])
            altered_attachment |= pack_i4(disabled) != raw
        self.assertTrue(altered_attachment, 'A real attached-mark case must differ when GPOS is disabled')

    def test_marks_do_not_add_descriptors_reveals_or_stock_cache_slots(self):
        line = 'بیشهٔ 123'
        result = self.stream.compile_stream([text('a'), control('END')], [line], self.font)
        glyphs = [r for r in result.records if r['type'] == 'glyph']
        self.assertEqual(len(glyphs), len(clusters_of(self.shape.normalize_persian(line))))
        self.assertEqual([g['logical_index'] for g in glyphs], list(range(len(glyphs))))
        self.assertEqual(len(result.data), 6 * len(glyphs) + 1)
        self.assertEqual(result.report['pages'][0]['decoded_bytes_upper_bound'], len(glyphs) + 1)
        self.assertEqual(result.report['pages'][0]['stock_texture_slots_upper_bound'], 0)
        self.assertEqual(self.stream.encode_stream(self.stream.decode_stream(result.data)), result.data)

    def test_color_name_control_boundaries_and_ltr_digits(self):
        source = [text('a'), control('COLOR', '41'), text('b'), control('COLOR', '40'),
                  {'type':'insert', 'name':'NAME'}, text('c'), control('END')]
        result = self.stream.compile_stream(source, ['بیشهٔ ', 'بُ ', ' 123'], self.font)
        controls = [r for r in result.records if r['type'] not in {'glyph','anchor'}]
        self.assertEqual(controls, [t for t in source if t['type'] != 'text'])
        glyphs = [r for r in result.records if r['type'] == 'glyph']
        keys = {g['index']:g['character'] for g in self.font['glyphs']}
        digits = [r['x'] for r in glyphs if keys[r['glyph_index']] in '123']
        self.assertEqual(digits, sorted(digits))
        self.assertEqual(result.report['pages'][0]['stock_texture_slots_upper_bound'], 8)
        self.assertEqual(sum(r['type'] == 'anchor' for r in result.records), 1)

    def test_marked_row_name_shrink_moves_every_left_cluster_together(self):
        source = [text('a'), {'type':'insert', 'name':'NAME'}, text('b'), control('END')]
        result = self.stream.compile_stream(source, ['باً ', ' باً'], self.font)
        anchor = next(r for r in result.records if r['type'] == 'anchor')
        resolved = self.stream.resolve_anchor_positions(result.records, {anchor['run_id']: 10},
                                                        font_metadata=self.font)
        delta = anchor['reserved_width'] - 10
        changed = 0
        for before, after in zip(result.records, resolved):
            if before['type'] == 'glyph' and before['x'] < anchor['x']:
                self.assertEqual(after['x'], before['x'] + delta, before)
                changed += 1
        self.assertGreater(changed, 1)

    def test_decoded_wire_two_marked_rows_use_font_bearings_for_name_shrink(self):
        source = [text('a'), {'type':'insert','name':'NAME'}, text('b'), control('NEWLINE'),
                  text('c'), {'type':'insert','name':'NAME'}, text('d'), control('END')]
        result = self.stream.compile_stream(source, ['باً ', ' باً', 'باً ', ' باً'], self.font)
        wire = self.stream.decode_stream(result.data)
        self.assertFalse(any('line_y' in r for r in wire))
        indexed = {g['index']:g for g in self.font['glyphs']}
        anchors = [r for r in wire if r['type']=='anchor']
        resolved = self.stream.resolve_anchor_positions(wire, {0:10,1:20}, font_metadata=self.font)
        for before, after in zip(wire,resolved):
            if before['type'] != 'glyph':
                continue
            row = before['y'] + indexed[before['glyph_index']].get('texture_shift_y',0)
            delta = sum(a['reserved_width'] - (10 if a['run_id']==0 else 20)
                        for a in anchors if a['y']==row and a['x']>before['x'])
            self.assertEqual(after['x'],before['x']+delta)

    def test_live_numeric_anchor_keeps_opcode_slots_and_same_row_shrink(self):
        metrics = [{'character': chr(code), 'advance': 6, 'ink_bbox':[0,1,7,14]}
                   for code in range(32,127)]
        for name in ('TIME', 'TOKENS', 'RACE_TIME'):
            source = [text('a'), {'type':'insert','name':name}, text('b'), control('END')]
            result = self.stream.compile_stream(source, ['باً ', ' باً 123'], self.font,
                                                stock_metrics=metrics)
            anchor = next(r for r in result.records if r['type'] == 'anchor')
            self.assertEqual([r for r in result.records if r['type']=='insert'], [source[1]])
            self.assertEqual(result.report['pages'][0]['stock_texture_slots_upper_bound'],
                             {'TIME':5, 'TOKENS':3, 'RACE_TIME':6}[name])
            self.assertEqual(self.stream.encode_stream(self.stream.decode_stream(result.data)), result.data)
            resolved = self.stream.resolve_anchor_positions(result.records, {0:10}, font_metadata=self.font)
            for before, after in zip(result.records, resolved):
                if before['type'] == 'glyph' and before['x'] < anchor['x']:
                    self.assertEqual(after['x'], before['x'] + anchor['reserved_width'] - 10)

    def test_mark_cannot_attach_across_control_token_boundary(self):
        source = [text('a'), control('COLOR','41'), text('b'), control('END')]
        with self.assertRaises(ValueError):
            self.stream.compile_stream(source, ['ه', 'ٔ'], self.font)

    def test_compact_marked_rows_have_common_baselines_and_real_ink_gaps(self):
        source = [text('a'), control('NEWLINE'), text('b'), control('NEWLINE'), text('c'), control('END')]
        result = self.stream.compile_stream(source, ['باً نِ', 'باً بُ', 'بیشهٔ'], self.font,
                                            compact_layout=True, line_height=14, max_lines=4)
        indexed = {g['index']:g for g in self.font['glyphs']}
        boxes = []
        for token in (0,2,4):
            glyphs = [r for r in result.records if r['type']=='glyph' and r['source_token']==token]
            baselines = {r['y'] + indexed[r['glyph_index']].get('texture_shift_y',0)
                         for r in glyphs}
            self.assertEqual(len(baselines),1)
            ink = [(r['y']+indexed[r['glyph_index']]['ink_bbox'][1],
                    r['y']+indexed[r['glyph_index']]['ink_bbox'][3]) for r in glyphs
                   if indexed[r['glyph_index']]['ink_bbox']]
            boxes.append((min(a for a,b in ink),max(b for a,b in ink)))
        self.assertTrue(all(a[1] < b[0] for a,b in zip(boxes,boxes[1:])))
        self.assertTrue(all(0 <= a < b <= 60 for a,b in boxes))

    def test_orphan_marks_and_out_of_cell_or_forged_bounds_fail_closed(self):
        for value in ('\u0654', ' \u0654', '\u200c\u0654', '\ufffc\u0654', 'A\u0654',
                      'ب\nُ', 'ب\u202eُ', 'بُُ', 'بُِّ', 'ب\u0301'):
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                self.shape.visual_glyphs(value)
        bad = json.loads(json.dumps(self.font))
        composite = next(g for g in bad['glyphs'] if len(g['character']) > 1)
        composite['ink_bbox'] = [0,0,17,16]
        with self.assertRaises(ValueError):
            self.stream.compile_stream([text('a'), control('END')], ['بیشهٔ'], bad)
        big = ImageFont.truetype(str(FONT), 30, layout_engine=ImageFont.Layout.RAQM)
        with self.assertRaises(ValueError):
            self.profile.rasterize_cell(big, next(k for k in self.by_char if len(k)>1), 11)

    def test_complete_local_bank_marks_are_retained_and_all_cells_fit(self):
        bank_path = Path(os.environ.get('OOTFA_CLUSTER_BANK', '/workspace/ootfa-translation/exports/dialogue-fa-drafts.json'))
        if not bank_path.exists():
            self.skipTest('Complete translation bank is external; set OOTFA_CLUSTER_BANK')
        bank = json.loads(bank_path.read_text())
        lines = [t for entry in bank['entries'] for t in entry['texts']]
        marked = [line for line in lines if any(unicodedata.category(c).startswith('M') for c in line)]
        observed = {}
        for line in marked:
            normalized = self.shape.normalize_persian(line)
            expected = clusters_of(normalized)
            shaped = self.shape.logical_glyphs(line)
            self.assertEqual(len(shaped), len(expected), line)
            for g, (_, cluster) in zip(shaped, expected):
                self.assertEqual(g.character[1:], cluster[1:], line)
                if len(g.character) > 1:
                    observed[g.character] = line
        output = self.directory / 'full-bank-marks'
        font = self.profile.compile_font_for_stream(FONT, output, list(observed.values()), max_pixel_size=12)
        atlas = (output / 'glyphs.i4').read_bytes()
        indexed = {g['character']:g for g in font['glyphs']}
        self.assertTrue(observed)
        for key in observed:
            self.assertIn(key, indexed)
            entry = indexed[key]
            cell = atlas[entry['offset']:entry['offset']+128]
            self.assertEqual(len(cell),128)
            self.assertIsNotNone(unpack_i4(cell).getbbox(), key)
            self.assertEqual(list(unpack_i4(cell).getbbox()), entry['ink_bbox'], key)


if __name__ == '__main__':
    unittest.main()
