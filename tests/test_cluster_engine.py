"""Focused host contracts for the new cluster engine; private generated assets."""
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw, ImageFont
from ootfa import shaping_v2, shaping_v3 as shape
from ootfa.font import pack_i4, unpack_i4
from ootfa.font_profile_v2 import compile_font_for_stream as compile_v2, strengthen_i4
from ootfa.font_profile_v3 import compile_font_for_stream, rasterize_cell, MARK_FEATURES
from ootfa.stream import StreamError
from ootfa import stream_v4, stream_v5

FONT = Path(__file__).resolve().parents[1] / 'assets/fonts/Vazirmatn-Regular.ttf'
END = {'type': 'control', 'name': 'END'}


class ClusterEngineTests(unittest.TestCase):
    def test_11px_four_marked_rows_keep_actual_ink_and_one_reveal_per_cluster(self):
        text = 'احتمالاً بیشهٔ پُر شِ'
        with tempfile.TemporaryDirectory() as directory:
            meta = compile_font_for_stream(FONT, Path(directory), [text], max_pixel_size=11)
            tokens = []
            for row in range(4):
                if row:
                    tokens.append({'type': 'control', 'name': 'NEWLINE'})
                tokens.append({'type': 'text', 'text': 'source'})
            with self.assertRaisesRegex(StreamError, 'colored ink exceeds'):
                stream_v5.compile_stream(tokens + [END], [text] * 4, meta,
                    compact_layout=True, max_lines=4, line_height=14)
            texts = ['بیشهٔ', 'احتمالاً', 'پُر', 'شِ']
            result = stream_v5.compile_stream(tokens + [END], texts, meta,
                compact_layout=True, max_lines=4, line_height=14)
            self.assertEqual(meta['pixel_size'], 11)
            glyphs = [r for r in result.records if r['type'] == 'glyph']
            self.assertEqual(len(glyphs), sum(len(shape.logical_glyphs(row)) for row in texts))
            self.assertTrue(any(g.get('texture_shift_y', 0) == 2 for g in meta['glyphs']))
            indexed = {g['index']: g for g in meta['glyphs']}
            for record in glyphs:
                box = indexed[record['glyph_index']]['ink_bbox']
                if box:
                    self.assertGreaterEqual(record['y'] + box[1], 0)
                    self.assertLessEqual(record['y'] + box[3], 60)
            self.assertEqual(stream_v5.encode_stream(stream_v5.decode_stream(result.data)), result.data)

    def test_exact_spelling_cluster_source_offsets_and_bounded_marks(self):
        text = 'بیشهٔ کُنشِ طبیعت احتمالاً'
        glyphs = shape.logical_glyphs(text)
        self.assertEqual(shape.normalize_persian(text), text)
        self.assertEqual(shape.normalize_persian('ا\u0653'), 'ا\u0653')
        self.assertEqual(len(glyphs), len(text) - 4)
        self.assertEqual([g.reveal_order for g in glyphs], list(range(len(glyphs))))
        self.assertEqual(shape.logical_clusters('هٔ\u200cبِ'), [('هٔ', 0), ('\u200c', 2), ('بِ', 3)])
        for bad in ('ِب', 'ب\u200cِ', ' ِ', 'Aِ', '\ufffcِ', 'ب\u0301', 'بِِ', 'بَُّ', 'ب\n', '\u202eب'):
            with self.subTest(bad=repr(bad)), self.assertRaises(ValueError):
                shape.logical_glyphs(bad)

    def test_canonical_composition_cluster_limits_fail_closed(self):
        for text in ('بآب', 'بأب', 'بإب', 'بإٓب', 'بإٔب', 'بؤب'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'canonical-composition'):
                shape.logical_glyphs(text)
        self.assertEqual(shape.normalize_persian('هٔ'), 'هٔ')

    def test_marks_do_not_change_joining_or_bidi_and_ligatures_stay_split(self):
        for plain, marked in [('بیب', 'بِیُبَ'), ('می\u200cروم', 'مِی\u200cرُوم'),
                              ('سلام 123 (Link)', 'سَلام 123 (Link)'), ('لا', 'لَا')]:
            expected = shaping_v2.visual_glyphs(plain)
            actual = [(key[0], index) for key, index in shape.visual_glyphs(marked)]
            self.assertEqual(actual, expected)
        self.assertEqual(len(shape.visual_glyphs('لَا')), 2)
        self.assertEqual(shape.visual_glyphs('بِ\u200d')[0][0], '\ufe91ِ')
        self.assertEqual(shape.visual_glyphs('بِ\u200cب')[1][0], '\ufe8fِ')

    def test_no_mark_font_pixels_indices_metrics_and_wire_are_identical(self):
        texts = ['بیب می\u200cروم؟', 'سلام 123 (Link)']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = compile_v2(FONT, root / 'old', texts)
            new = compile_font_for_stream(FONT, root / 'new', texts)
            self.assertEqual(old['glyphs'], new['glyphs'])
            self.assertEqual((root/'old/glyphs.i4').read_bytes(), (root/'new/glyphs.i4').read_bytes())
            source = [{'type':'text','text':'English'}, {'type':'control','name':'COLOR','args_hex':'42'},
                      {'type':'text','text':' words'}, {'type':'insert','name':'NAME'}, END]
            for options in ({}, dict(compact_layout=True, line_height=14, max_lines=4)):
                a = stream_v4.compile_stream(source, ['بیب ', 'می\u200cروم؟ '], old, **options)
                b = stream_v5.compile_stream(source, ['بیب ', 'می\u200cروم؟ '], new, **options)
                self.assertEqual(a.data, b.data)

    def test_composite_pixels_are_actual_raqm_cluster_not_standalone_marks(self):
        font = ImageFont.truetype(str(FONT),12,layout_engine=ImageFont.Layout.BASIC)
        raqm = ImageFont.truetype(str(FONT),12,layout_engine=ImageFont.Layout.RAQM)
        for key in ('\ufeeaٔ', '\ufee9ٔ', '\ufe92ِ', '\ufe8dً', '\ufeb6ِ'):
            actual, metadata = rasterize_cell(font, key, 11)
            source = shape.raster_source(key)
            reference = Image.new('L',(48,48))
            ImageDraw.Draw(reference).text((16+metadata['texture_shift_x'],27+metadata['texture_shift_y']),
                source,font=raqm,fill=255,anchor='ls',direction='rtl',language='fa',features=MARK_FEATURES)
            self.assertEqual(actual,strengthen_i4(pack_i4(reference.crop((16,16,32,32)))))
            bounds = reference.getbbox()
            self.assertTrue(bounds[0]>=16 and bounds[1]>=16 and bounds[2]<=32 and bounds[3]<=32)
            self.assertEqual(metadata['advance'],float(font.getlength(key[0])))
        with self.assertRaisesRegex(ValueError,'bounds|ink'):
            rasterize_cell(ImageFont.truetype(str(FONT),14,layout_engine=ImageFont.Layout.BASIC),'\ufeb6ِ',11)

    def test_wrapping_reveal_roundtrip_and_controls_are_atomic(self):
        text='بیشهٔ طبیعت بیشهٔ طبیعت بیشهٔ طبیعت'
        with tempfile.TemporaryDirectory() as directory:
            meta=compile_font_for_stream(FONT,Path(directory),[text,'احتمالاً'])
            compiled=stream_v5.compile_stream([{'type':'text','text':'English'},END],[text],meta,
                                             width=90,auto_wrap=True,max_lines=6)
            glyphs=[r for r in compiled.records if r['type']=='glyph']
            self.assertEqual(len(glyphs),len(shape.logical_glyphs(text)))
            self.assertEqual([r['logical_index'] for r in glyphs],list(range(len(glyphs))))
            self.assertEqual(stream_v5.encode_stream(stream_v5.decode_stream(compiled.data)),compiled.data)
            self.assertTrue(compiled.report['pages'][0]['generated_newlines'])
            with self.assertRaisesRegex(StreamError,'same text token'):
                stream_v5.compile_stream([{'type':'text','text':'a'},{'type':'control','name':'COLOR','args_hex':'42'},
                                          {'type':'text','text':'b'},END],['ه','ٔ'],meta)
            with self.assertRaisesRegex(StreamError,'atomic source control'):
                stream_v5.compile_stream([{'type':'text','text':'a'},END],
                                         [{'type':'text','text':'هٔ'},{'type':'control','name':'BOX_BREAK'}],meta)


if __name__=='__main__': unittest.main()
