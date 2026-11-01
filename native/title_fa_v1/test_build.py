"""Source-bound title geometry and real stock texture conversion checks."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from PIL import Image

MODULE = Path(__file__).with_name('build.py')
spec = importlib.util.spec_from_file_location('title_fa_v1', MODULE)
title = importlib.util.module_from_spec(spec)
spec.loader.exec_module(title)
SOURCE = title.ROOT / 'private/builds/restored-20261030/zelda-oot-reference'


class TitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='title-v08-tests-', dir=title.ROOT / 'private')
        cls.output = Path(cls.temporary.name)
        cls.manifest = title.generate(SOURCE, cls.output)
        cls.digest = title.sha(cls.output / 'manifest.json')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_exact_source_patch_and_native_prompt_conditions(self):
        source = (SOURCE / title.ACTOR).read_text()
        patched = title.patch_source(source)
        with self.assertRaisesRegex(ValueError, 'hash'):
            title.patch_source(source + '\n')
        self.assertNotIn('pressStartFontIndices', patched)
        self.assertNotIn('noControllerFontIndices', patched)
        self.assertIn('gSaveContext.fileNum == 0xFEDC', patched)
        self.assertIn('this->copyrightAlpha >= 200.0f', patched)
        self.assertIn('if (++textFadeTimer >= 26)', patched)
        self.assertIn('if (--textFadeTimer == 0)', patched)
        self.assertNotIn('EnMag_DrawTextureI8(&gfx, gTitleTheLegendOfTextTex', patched)
        self.assertNotIn('EnMag_DrawTextureI8(&gfx, gTitleOcarinaOfTimeTMTextTex', patched)
        self.assertIn('sOotfaTitleSubtitleTex, 160, 24, 80', patched)
        init = patched[patched.index('void EnMag_Init(Actor* thisx, PlayState* play) {'):
                       patched.index('void EnMag_Destroy(Actor* thisx, PlayState* play) {')]
        self.assertIn('Font* font = &this->font;', init)
        self.assertIn('Font_LoadOrderedFont(font);', init)

    def test_text_is_logical_shaped_native_size_and_inside_visible_geometry(self):
        for entry in self.manifest['entries']:
            if 'metrics' not in entry:
                continue
            metric = entry['metrics']
            self.assertFalse(metric['rescaled'])
            self.assertFalse(metric['manual_bidi'])
            self.assertFalse(metric['manual_shaping'])
            self.assertEqual(metric['direction'], 'rtl')
            self.assertEqual(metric['language'], 'fa')
            if entry['target_png'] is None:
                self.assertLessEqual(entry['byte_length'], 4096)
                left, top, right, bottom = metric['screen_rect']
                self.assertLessEqual(right, 320)
                self.assertLessEqual(bottom, 198)
                self.assertGreaterEqual(left, 0)
                self.assertGreaterEqual(top, 0)
        self.assertEqual(self.manifest['texts']['press_start'], 'دکمهٔ Start را بزنید')
        self.assertEqual(self.manifest['coverage'], ['title.zelda_logo', 'title.legend',
            'title.subtitle', 'title.press_start', 'title.no_controller'])

    def test_clean_outer_art_pixels_preserved_and_english_caption_assets_empty(self):
        old = Image.open(SOURCE / title.EXTRACTED / 'gTitleZeldaShieldLogoTex.rgba32.png').convert('RGBA')
        new = Image.open(self.output / 'gTitleZeldaShieldLogoTex.rgba32.png').convert('RGBA')
        x1, y1, x2, y2 = self.manifest['plaque_rect']
        for y in range(160):
            for x in range(160):
                if not (x1 <= x <= x2 and y1 <= y <= y2):
                    self.assertEqual(new.getpixel((x,y)), old.getpixel((x,y)))
        for name in ('gTitleTheLegendOfTextTex', 'gTitleOcarinaOfTimeTMTextTex'):
            self.assertFalse(any((self.output / (name + '.i8.bin')).read_bytes()))

    def test_binary_packing_and_nine_tile_offsets(self):
        image = Image.new('L', (4,1))
        image.putdata([0, 15, 16, 255])
        self.assertEqual(title.encode_texture(image, 'i4'), b'\x00\x1f')
        masks = [entry for entry in self.manifest['entries'] if entry['format'] == 'i4']
        self.assertEqual(len(masks), 9)
        for i, entry in enumerate(masks):
            self.assertEqual(int(entry['segment_offset'], 16), 0x19B00 + 0x800*i)
            self.assertEqual(entry['byte_length'], 0x800)

    def test_manifest_png_binary_consistency_and_selected_digest(self):
        title.validate_assets(SOURCE, self.output, self.digest)
        with self.assertRaisesRegex(ValueError, 'manifest hash'):
            title.validate_assets(SOURCE, self.output, '0'*64)
        entry = self.manifest['entries'][-1]
        binary = self.output / entry['binary']
        original = binary.read_bytes()
        try:
            binary.write_bytes(bytes([1]) + original[1:])
            with self.assertRaisesRegex(ValueError, 'asset hash'):
                title.validate_assets(SOURCE, self.output, self.digest)
        finally:
            binary.write_bytes(original)

    def test_actual_stock_png_converter_matches_every_texture(self):
        converter = SOURCE / 'tools/assets/build_from_png/build_from_png'
        converted = self.output / 'converted'
        converted.mkdir(exist_ok=True)
        for entry in self.manifest['entries']:
            result = subprocess.run([str(converter), str(self.output / entry['png']),
                                     str(converted) + '/', str(self.output)],
                                    capture_output=True, text=True, check=True)
            self.assertEqual(title.inc_bytes(converted / entry['inc']),
                             (self.output / entry['binary']).read_bytes(), entry['symbol'])

    def test_protected_build_install_refuses(self):
        with self.assertRaisesRegex(ValueError, 'protected'):
            title.install(SOURCE, self.output, self.digest, SOURCE)
        with self.assertRaisesRegex(ValueError, 'protected'):
            title.install(SOURCE, self.output, self.digest, title.ROOT / 'private/builds/oot-v5-sample-20261101')

    def test_final_object_readback_rejects_changed_texture_and_unrelated_bytes(self):
        original = bytes([73]) * 0x1F440
        payload = bytearray(original)
        for entry in self.manifest['entries']:
            if entry['segment_offset'] is not None:
                offset = int(entry['segment_offset'], 16)
                raw = (self.output / entry['binary']).read_bytes()
                payload[offset:offset+len(raw)] = raw
        report = title.verify_object_payload(bytes(payload), original, self.output, self.digest, SOURCE)
        self.assertEqual(len(report['exact_textures']), 12)
        payload[0] ^= 1
        with self.assertRaisesRegex(ValueError, 'Unrelated'):
            title.verify_object_payload(bytes(payload), original, self.output, self.digest, SOURCE)
        payload[0] ^= 1
        payload[0x300] ^= 1
        with self.assertRaisesRegex(ValueError, 'texture differs'):
            title.verify_object_payload(bytes(payload), original, self.output, self.digest, SOURCE)

    def test_final_overlay_readback_requires_all_three_unique_aligned_textures(self):
        payload = b'\x99' * 8
        for entry in self.manifest['entries']:
            if entry['segment_offset'] is None:
                payload += (self.output / entry['binary']).read_bytes() + b'\x99' * 8
        report = title.verify_overlay_payload(payload, self.output, self.digest, SOURCE)
        self.assertEqual(len(report['exact_runtime_textures']), 3)
        with self.assertRaisesRegex(ValueError, 'one aligned'):
            title.verify_overlay_payload(b'\x99' + payload, self.output, self.digest, SOURCE)
        with self.assertRaisesRegex(ValueError, 'one aligned'):
            title.verify_overlay_payload(payload + payload, self.output, self.digest, SOURCE)


if __name__ == '__main__':
    unittest.main()
