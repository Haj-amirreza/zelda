"""Real native cells, independent logical-word outlines and layout regressions."""
import ctypes as C
import json
from pathlib import Path
import sys
import tempfile
import unittest

from ootfa import font_profile_v5 as profile, shaping_v3 as shape, stream_v5, stream_v6
from ootfa.font import unpack_i4
from ootfa.glyph_raster_v5 import GlyphRaster
from test_cluster_contract_independent import PositionedOracle, BASE_MARKS, control, text

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT/'assets/fonts/Vazirmatn-Medium.ttf'
sys.path.insert(0, str(ROOT/'scripts'))


class MediumOracle(PositionedOracle):
    def __init__(self):
        super().__init__()
        h = self.hb
        h.hb_font_destroy(self.font); h.hb_face_destroy(self.face); h.hb_blob_destroy(self.blob)
        self.blob = h.hb_blob_create_from_file_or_fail(str(FONT).encode())
        self.face = h.hb_face_create(self.blob, 0); self.font = h.hb_font_create(self.face)
        h.hb_ot_font_set_funcs(self.font)
        h.hb_font_set_scale.argtypes = [C.c_void_p, C.c_int, C.c_int]
        h.hb_font_set_scale(self.font, 12*64, 12*64)
        self.signatures.clear()


class FontChoiceV5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.temp.name)
        cls.font = profile.compile_font_for_stream(FONT, cls.out/'font',
            [*BASE_MARKS, 'چی می‌خوای؟', 'ماهی‌ام رو وزن کن.', 'کمی گپ بزنیم.', 'می‌خوام تموم کنم.'])
        cls.cells = (cls.out/'font/glyphs.i4').read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_native_size_complete_ink_and_explicit_missing_glyph(self):
        self.assertEqual((self.font['pixel_size'], self.font['font_weight']), (12, 500))
        self.assertEqual(len(self.cells), self.font['glyph_count']*128)
        for g in self.font['glyphs']:
            actual = unpack_i4(self.cells[g['offset']:g['offset']+128]).getbbox()
            self.assertEqual(g['ink_bbox'], list(actual) if actual else None)
            if not g['character'].isspace():
                self.assertIsNotNone(actual, g['character'])
        raster = GlyphRaster(FONT, 12)
        try:
            with self.assertRaisesRegex(ValueError, 'missing-logical-glyph'):
                raster.glyph('\U0010fffd')
        finally:
            raster.close()
        with self.assertRaises(ValueError):
            profile.compile_font_for_stream(FONT, self.out/'small', ['سلام'], max_pixel_size=11)

    def test_contextual_ids_match_independent_whole_logical_word(self):
        oracle, raster = MediumOracle(), GlyphRaster(FONT, 12)
        try:
            for cluster in (*BASE_MARKS, 'ی', 'ک', 'گ', 'پ'):
                for word in (cluster, 'ب'+cluster, cluster+'ب', 'ب'+cluster+'ب'):
                    expected = oracle.positioned(word)
                    for glyph in shape.logical_glyphs(word):
                        _, _, advance, gids = raster.glyph(glyph.character)
                        with self.subTest(word=word, key=glyph.character):
                            self.assertEqual([oracle.signature(g) for g in gids],
                                             [p[0] for p in expected[glyph.source_index]])
                            # Independent nominal advances: pair kerning is
                            # explicitly disabled in reusable atlas entries.
                            self.assertEqual(advance, round(sum(p[0][0] for p in expected[glyph.source_index])/64))
        finally:
            raster.close(); oracle.close()

    def test_choice_arrow_alignment_fits_without_changing_controls(self):
        source = [text('a'), control('NEWLINE'), control('THREE_CHOICE'), text('b'),
                  control('NEWLINE'), text('c'), control('NEWLINE'), text('d'), control('END')]
        translations = ['چی می‌خوای؟', 'ماهی‌ام رو وزن کن.', 'کمی گپ بزنیم.', 'می‌خوام تموم کنم.']
        options = dict(compact_layout=True, max_lines=4, line_height=14, allow_choices=True,
                       compact_icon_offset=2, compact_height=63)
        with self.assertRaises(stream_v5.StreamError):
            stream_v5.compile_stream(source, translations, self.font, **options)
        result = stream_v6.compile_stream(source, translations, self.font, **options)
        choice = result.report['pages'][0]['choice']
        self.assertEqual(choice['count'], 3)
        self.assertTrue(all(y+12 <= 63 for y in choice['cursor_y']))
        self.assertTrue(any(l.get('choice_cursor_offset', 0) > 0 for l in result.report['pages'][0]['lines']))
        self.assertEqual([r for r in result.records if r['type']=='control'],
                         [r for r in source if r['type']=='control'])

    def test_soft_newline_preserves_source_control_and_reveal_order(self):
        source = [text('a'), control('NEWLINE'), text('b'), control('END')]
        result = stream_v6.compile_stream(source, ['ماهی ', 'کوچک'], self.font, soft_newlines=(1,))
        self.assertEqual(len(result.report['pages'][0]['lines']), 1)
        self.assertEqual([r['name'] for r in result.records if r['type']=='control'], ['NEWLINE', 'END'])
        self.assertEqual([r['logical_index'] for r in result.records if r['type']=='glyph'], list(range(9)))
        for invalid in ((0,), (1, 1), (True,), (99,)):
            with self.assertRaises(stream_v6.StreamError):
                stream_v6.compile_stream(source, ['ماهی ', 'کوچک'], self.font, soft_newlines=invalid)
        with self.assertRaisesRegex(stream_v6.StreamError, 'not allowed'):
            stream_v6.compile_stream(source, ['ماهی ', 'کوچک'], self.font, soft_newlines=(1,), allow_ocarina=True)

    def test_compact_controller_icons_keep_native_right_edge_guard(self):
        source = [{'type':'icon','name':'A'}, control('END')]
        # Check the actual stock name rather than depending on this test's alias.
        from ootfa.messages import ICONS
        source[0]['name'] = ICONS[0x9F]
        result = stream_v6.compile_stream(source, [], self.font, compact_layout=True, line_height=14,
                                         max_lines=4, compact_icon_offset=2)
        icon = next(r for r in result.records if r['type']=='stock_icon')
        self.assertLessEqual(icon['x'], 224)
        self.assertLessEqual(icon['x']+12, 240)
