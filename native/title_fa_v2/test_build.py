"""Actual retail layout/profile proofs and fontless title regression guards."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


title = module('fontless_title_tests', 'build.py')
compiler = module('fontless_title_compiler_tests', 'compile_check.py')
SOURCE = title.ROOT / 'private/builds/restored-20261030/zelda-oot-reference'


class FontlessTitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='title-v08-v2-tests-', dir=title.ROOT / 'private')
        cls.root = Path(cls.temporary.name)
        cls.assets = cls.root / 'title-v08-generated'
        cls.manifest = title.generate(SOURCE, cls.assets)
        cls.digest = title.sha(cls.assets / 'manifest.json')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_only_two_constructor_lines_differ_from_accepted_title_source(self):
        v1 = (title.PARENT_ASSETS / 'z_en_mag.c').read_text()
        expected = v1.replace('    Font* font = &this->font;\n', '').replace('    Font_LoadOrderedFont(font);\n', '')
        self.assertEqual((self.assets / 'z_en_mag.c').read_text(), expected)
        self.assertEqual(title.patch_source((SOURCE / title.ACTOR).read_text()), expected)
        self.assertNotIn('this->font', expected)
        self.assertEqual(expected.count('EnMag_DrawCharTexture('), 1)  # unused definition stays
        self.assertIn('    /**/ sizeof(EnMag),', expected)
        with self.assertRaisesRegex(ValueError, 'hash'):
            title.patch_source((SOURCE / title.ACTOR).read_text() + '\n')

    def test_header_preserves_actor_and_all_remaining_fields_at_retail_offsets(self):
        old = (SOURCE / title.HEADER).read_text()
        new = (self.assets / 'z_en_mag.h').read_text()
        self.assertIn('Actor actor;', new)
        self.assertIn('char unk_14C[0x0004];', new)
        self.assertNotIn('Font font;', new)
        self.assertIn('retail US size = 0x0190 (DEBUG_FEATURES=0)', new)
        for field, value in title.LAYOUT.items():
            self.assertRegex(new, r'/\* 0x%04X \*/[^\n]*\b%s\b' % (value, field))
        self.assertEqual(title.OLD_ACTOR_SIZE - title.NEW_ACTOR_SIZE, title.FONT_SIZE)
        with self.assertRaisesRegex(ValueError, 'hash'):
            title.patch_header(old + '\n')

    def test_all_fifteen_textures_and_runtime_include_are_byte_identical_to_v1(self):
        self.assertEqual(len(self.manifest['entries']), 15)
        for entry in self.manifest['entries']:
            for key in ('png', 'binary', 'inc'):
                self.assertEqual((self.assets / entry[key]).read_bytes(),
                                 (title.PARENT_ASSETS / entry[key]).read_bytes())
        self.assertEqual((self.assets / 'ootfa_title_fa_v1.inc').read_bytes(),
                         (title.PARENT_ASSETS / 'ootfa_title_fa_v1.inc').read_bytes())
        title.validate_assets(SOURCE, self.assets, self.digest)

    def test_changed_asset_or_explicit_manifest_hash_refuses(self):
        with self.assertRaisesRegex(ValueError, 'manifest hash'):
            title.validate_assets(SOURCE, self.assets, '0' * 64)
        binary = self.assets / self.manifest['entries'][0]['binary']
        original = binary.read_bytes()
        try:
            binary.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            with self.assertRaisesRegex(ValueError, 'asset differs'):
                title.validate_assets(SOURCE, self.assets, self.digest)
        finally:
            binary.write_bytes(original)

    def test_external_typed_consumer_is_rejected(self):
        fake = self.root / 'consumer-audit'
        (fake / 'src').mkdir(parents=True)
        (fake / 'src/external.c').write_text('EnMag* titleActor;\n')
        with self.assertRaisesRegex(ValueError, 'External EnMag consumer'):
            title.audit_consumers(fake)
        audit = self.manifest['consumer_audit']
        self.assertEqual(audit['external_consumers'], [])
        self.assertEqual({row['path'] for row in audit['matching_files']},
                         {str(title.ACTOR), str(title.HEADER), 'src/n64dd/z_n64dd.c'})

    def test_actual_gcc_and_ido_layouts_and_compiled_profile_sizes(self):
        result = compiler.run(SOURCE, self.assets, self.digest)
        self.assertEqual(result['gcc_syntax'], 'passed')
        self.assertEqual(result['ido_mips2_O2'], 'passed')
        self.assertEqual(result['actor_profile']['instanceSize'], 400)
        self.assertEqual(result['actor_profile']['old_instanceSize'], 58136)
        self.assertEqual(result['actor_profile']['reclaimed_bytes'], 57736)
        self.assertEqual(result['profile_prefix_unchanged'], '0171060000000030014a0000')
        self.assertEqual(result['layout_proofs'][0]['values'], result['layout_proofs'][1]['values'])

    def test_actual_profile_readback_rejects_old_size_and_invalid_offsets(self):
        payload = bytearray(0x20)
        struct.pack_into('>I', payload, 12, title.NEW_ACTOR_SIZE)
        self.assertEqual(title.verify_profile_payload(bytes(payload), 0)['instanceSize'], 400)
        struct.pack_into('>I', payload, 12, title.OLD_ACTOR_SIZE)
        with self.assertRaisesRegex(ValueError, 'did not shrink'):
            title.verify_profile_payload(bytes(payload), 0)
        for offset in (-4, 1, 4):
            with self.assertRaisesRegex(ValueError, 'Invalid'):
                title.verify_profile_payload(bytes(payload), offset)

    def test_frozen_source_and_failed_v6_install_are_protected(self):
        for target in (SOURCE, title.ROOT / 'private/builds/oot-v6-sample-20261102',
                       title.ROOT / 'private/builds/oot-v5-sample-20261101'):
            with self.assertRaisesRegex(ValueError, 'protected'):
                title.install(SOURCE, self.assets, self.digest, target)
        self.assertEqual(title.sha(title.PARENT_ASSETS / 'manifest.json'), title.PARENT_MANIFEST_SHA256)
        self.assertEqual(title.sha(title.V1_PATH), title.V1_SHA256)

    def test_install_and_verify_include_the_local_actor_header(self):
        with tempfile.TemporaryDirectory(prefix='title-v08-v2-install-', dir=title.ROOT / 'private/builds') as directory:
            target = Path(directory)
            for relative in (title.ACTOR, title.HEADER):
                (target / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCE / relative, target / relative)
            (target / title.base.EXTRACTED).mkdir(parents=True)
            result = title.install(SOURCE, self.assets, self.digest, target)
            self.assertEqual(result['memory']['new_sizeof_EnMag'], 400)
            converter_output = target / 'build/ntsc-1.0/assets/objects/object_mag'
            converter_output.mkdir(parents=True)
            for entry in self.manifest['entries']:
                if entry['target_png']:
                    shutil.copyfile(self.assets / entry['inc'], converter_output / entry['inc'])
            self.assertEqual(len(title.verify(SOURCE, self.assets, self.digest, target)['converter_assets']), 12)
            (target / title.HEADER).write_text((target / title.HEADER).read_text() + '\n')
            with self.assertRaisesRegex(ValueError, 'source/header differs'):
                title.verify(SOURCE, self.assets, self.digest, target)

    def test_v1_compatible_final_rom_texture_readback_helpers(self):
        original = b'\x99' * 0x1F440
        payload = bytearray(original)
        overlay = b'\x99' * 8
        for entry in self.manifest['entries']:
            raw = (self.assets / entry['binary']).read_bytes()
            if entry['segment_offset'] is not None:
                offset = int(entry['segment_offset'], 16)
                payload[offset:offset + len(raw)] = raw
            else:
                overlay += raw + b'\x99' * 8
        self.assertEqual(len(title.verify_object_payload(bytes(payload), original, self.assets,
                         self.digest, SOURCE)['exact_textures']), 12)
        self.assertEqual(len(title.verify_overlay_payload(overlay, self.assets,
                         self.digest, SOURCE)['exact_runtime_textures']), 3)


if __name__ == '__main__':
    unittest.main()
