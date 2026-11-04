"""Real-pixel, independent GPOS and clipping contracts for the weighted atlas."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw, ImageFont

from ootfa import font_profile_v3, font_profile_v4 as profile, shaping_v3 as shape
from ootfa.font import pack_i4, unpack_i4
from test_cluster_contract_independent import BASE_MARKS, PositionedOracle

ROOT = Path(__file__).resolve().parents[1]
REGULAR = ROOT / 'assets/fonts/Vazirmatn-Regular.ttf'
SEMIBOLD = ROOT / 'assets/fonts/Vazirmatn-SemiBold.ttf'
WORDS = ['آیا آن را حس می‌کنی؟', 'سایهٔ شری که بر این قلمرو فرو می‌افکند...',
         'دینگ‌دانگ، دینگ‌دانگ!', 'الان ساعت 22:31 است.', 'احتمالاً پُر از شِکوه است.']


class SemiBoldOracle(PositionedOracle):
    """Use native HB outlines/GPOS for the actual pinned600weight font."""
    def __init__(self):
        super().__init__()
        hb = self.hb
        hb.hb_font_destroy(self.font)
        hb.hb_face_destroy(self.face)
        hb.hb_blob_destroy(self.blob)
        self.blob = hb.hb_blob_create_from_file_or_fail(str(SEMIBOLD).encode())
        if not self.blob:
            raise RuntimeError('Pinned SemiBold font unavailable to native HarfBuzz')
        self.face = hb.hb_face_create(self.blob, 0)
        self.font = hb.hb_font_create(self.face)
        hb.hb_ot_font_set_funcs(self.font)
        self.signatures.clear()


class FontQualityV4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parent = ROOT / 'private/font-quality-review-v4-tests'
        parent.mkdir(parents=True, exist_ok=True)
        cls.directory = Path(tempfile.mkdtemp(prefix='proof-', dir=parent))
        bank = json.loads((ROOT / 'translations/cluster-bank-20261103/dialogue-fa-drafts.json').read_text())
        cls.lines = [text for entry in bank['entries'] for text in entry['texts']]
        cls.font = profile.compile_font_for_stream(SEMIBOLD, cls.directory / 'semibold12', cls.lines)
        cls.atlas = (cls.directory / 'semibold12/glyphs.i4').read_bytes()
        cls.by_char = {g['character']: g for g in cls.font['glyphs']}

    def test_actual_corpus_12px_semibold_and_individual_guard_bounds(self):
        self.assertEqual(hashlib.sha256(SEMIBOLD.read_bytes()).hexdigest(), profile.SEMIBOLD_SHA256)
        self.assertEqual((self.font['pixel_size'], self.font['font_weight']), (12, 600))
        self.assertEqual(self.font['weight_profile'], 'SemiBold')
        self.assertEqual(self.font['coverage_gamma'], .9)
        self.assertEqual(len(self.atlas), self.font['glyph_count'] * 128)
        self.assertTrue(any(len(g['character']) == 1 and g['texture_shift_y'] for g in self.font['glyphs']))
        basic = ImageFont.truetype(str(SEMIBOLD), 12, layout_engine=ImageFont.Layout.BASIC)
        raqm = ImageFont.truetype(str(SEMIBOLD), 12, layout_engine=ImageFont.Layout.RAQM)
        for entry in self.font['glyphs']:
            key = entry['character']
            with self.subTest(key=key):
                face = basic if len(key) == 1 else raqm
                options = {} if len(key) == 1 else dict(direction='rtl', language='fa', features=profile.MARK_FEATURES)
                source = entry['raster_source']
                guard = Image.new('L', (64, 64))
                ImageDraw.Draw(guard).text((24 + entry['texture_shift_x'],
                    24 + self.font['baseline'] + entry['texture_shift_y']), source,
                    font=face, fill=255, anchor='ls', **options)
                bounds = guard.getbbox()
                if bounds:
                    self.assertTrue(bounds[0] >= 24 and bounds[1] >= 24 and bounds[2] <= 40 and bounds[3] <= 40)
                expected = profile.strengthen_i4(pack_i4(guard.crop((24, 24, 40, 40))), .9)
                actual = self.atlas[entry['offset']:entry['offset'] + 128]
                self.assertEqual(actual, expected)
                ink = unpack_i4(actual).getbbox()
                self.assertEqual(entry['ink_bbox'], list(ink) if ink else None)
                self.assertEqual(entry['advance'], float(basic.getlength(key[0])))

    def test_semibold_contextual_outlines_and_gpos_match_logical_clusters(self):
        oracle = SemiBoldOracle()
        count = 0
        try:
            for cluster in BASE_MARKS:
                for text in (cluster, 'ب' + cluster, cluster + 'ب', 'ب' + cluster + 'ب'):
                    expected = oracle.positioned(text)
                    for glyph in shape.logical_glyphs(text):
                        if len(glyph.character) > 1:
                            with self.subTest(text=text, glyph=glyph.character):
                                source = self.by_char[glyph.character]['raster_source']
                                self.assertEqual(oracle.positioned(source)[0], expected[glyph.source_index])
                                count += 1
        finally:
            oracle.close()
        self.assertEqual(count, 88)

    def test_native_semibold_coverage_exceeds_old_thin_profile_without_geometry_scaling(self):
        old = font_profile_v3.compile_font_for_stream(REGULAR, self.directory / 'old-thin11', WORDS,
                                                     max_pixel_size=11, coverage_gamma=.8)
        old_atlas = (self.directory / 'old-thin11/glyphs.i4').read_bytes()
        old_by = {g['character']: g for g in old['glyphs']}
        def coverage(blob):
            return sum((value >> 4) + (value & 15) for value in blob)
        old_coverage = new_coverage = 0
        for text in WORDS:
            for key, _ in shape.visual_glyphs(text):
                before, after = old_by[key], self.by_char[key]
                old_coverage += coverage(old_atlas[before['offset']:before['offset'] + 128])
                new_coverage += coverage(self.atlas[after['offset']:after['offset'] + 128])
        self.assertGreater(new_coverage, old_coverage * 1.15)
        report = {'sample_texts': WORDS, 'old_profile': 'Regular11px/gamma0.8',
                  'new_profile': 'SemiBold12px/gamma0.9', 'old_i4_coverage_sum': old_coverage,
                  'new_i4_coverage_sum': new_coverage, 'coverage_ratio': new_coverage / old_coverage,
                  'note': 'Actualnative-sizefontcoverage, not proof ofdevice readability; no image scaling in nativecells'}
        (self.directory / 'coverage-comparison.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')

    def test_explicit_regular_fallback_weight_hash_and_gamma_contracts(self):
        result = profile.compile_font_for_stream(REGULAR, self.directory / 'regular11', WORDS, max_pixel_size=11)
        self.assertEqual((result['pixel_size'], result['font_weight'], result['coverage_gamma']), (11, 400, .65))
        explicit = profile.compile_font_for_stream(SEMIBOLD, self.directory / 'explicit11', WORDS,
            max_pixel_size=11, coverage_gamma=.75)
        self.assertEqual((explicit['pixel_size'], explicit['coverage_gamma']), (11, .75))
        for size in (True, 10, 13, 14):
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, 'explicit11px or12px'):
                profile.compile_font_for_stream(SEMIBOLD, self.directory / f'bad-size-{size}', WORDS,
                    max_pixel_size=size)
        corrupted = self.directory / 'wrong-font.ttf'
        corrupted.write_bytes(SEMIBOLD.read_bytes() + b'changed')
        output = self.directory / 'bad-hash-output'
        with self.assertRaisesRegex(ValueError, 'pinned'):
            profile.compile_font_for_stream(corrupted, output, WORDS)
        self.assertFalse(output.exists())
        with self.assertRaisesRegex(ValueError, 'finite'):
            profile.compile_font_for_stream(SEMIBOLD, self.directory / 'bad-gamma', WORDS,
                coverage_gamma=float('nan'))
        with self.assertRaises(ValueError):
            profile.compile_font_for_stream(SEMIBOLD, self.directory / 'orphan', ['ِب'])

    def test_oversize_individual_cells_refuse_rather_than_crop_or_shrink(self):
        basic = ImageFont.truetype(str(SEMIBOLD), 13, layout_engine=ImageFont.Layout.BASIC)
        raqm = ImageFont.truetype(str(SEMIBOLD), 13, layout_engine=ImageFont.Layout.RAQM)
        refused = 0
        for entry in self.font['glyphs']:
            key = entry['character']
            face = basic if len(key) == 1 else raqm
            options = {} if len(key) == 1 else dict(direction='rtl', language='fa', features=profile.MARK_FEATURES)
            left, top, right, bottom = face.getbbox(entry['raster_source'], anchor='ls', **options)
            if right - min(0, left) > 16 or bottom - top > 16:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'bounds|ink'):
                    profile.rasterize_cell(basic, key, 13)
                refused += 1
        self.assertGreater(refused, 0)
