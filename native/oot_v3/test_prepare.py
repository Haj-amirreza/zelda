"""Source edit boundaries, immutable destinations and typed bank generation."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("ootfa_v3_prepare_reconstructed", HERE / "prepare.py")
prepare = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare)


class PrepareTests(unittest.TestCase):
    def test_english_only_replacement_and_atomic_descriptor_bytes(self):
        source = ('DEFINE_MESSAGE(0x1234, TYPE, POS,\n'
                  'MSG("jpn (string)" /* ) */),\n'
                  'MSG("english (old)"),\nMSG("ger"),\nMSG("fra"))\n')
        wire = bytes((3, 1, 0, 2, 3, 4, 0x12, 0x03, 0x02, 2, 0, 0))
        patched = prepare.replace_english_message(source, "0x1234", wire)
        self.assertIn('MSG("jpn (string)" /* ) */)', patched)
        self.assertIn('MSG("ger"),\nMSG("fra"))', patched)
        self.assertNotIn('english (old)', patched)
        self.assertIn('0x03,0x01,0x00,0x02,0x03,0x04,0x12,0x03,0x02,', patched)
        # Descriptor/control operands 02 remain; MSG itself supplies final END.
        self.assertNotIn('0x02,0x00,0x00,', patched)

    def test_protected_destinations_rejected_before_reads_or_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "pristine"
            source.mkdir()
            for output in (source, source / "src/code", Path('/tmp/zelda-oot-reference/src/code'),
                           Path('/tmp/zelda-oot-persian/font')):
                with self.subTest(output=output), self.assertRaisesRegex(ValueError, "Refusing"):
                    prepare.prepare(source, Path('missing-catalog'), [], output, ['0x1095'])
            self.assertEqual(list(source.iterdir()), [])

    def test_split_nes_definition_preserves_same_id_japanese_definition(self):
        japanese = ('DEFINE_MESSAGE_JPN(0x1234, TYPE, POS,\n'
                    'MSG("jpn"),MSG("unused"),MSG("unused"),MSG("unused"))\n')
        english = ('DEFINE_MESSAGE_NES(0x1234, TYPE, POS,\n'
                   'MSG("unused"),MSG("old English"),MSG("ger"),MSG("fra"))\n')
        patched = prepare.replace_english_message(japanese + english, '0x1234', bytes((3, 1, 0, 0, 4, 8, 2)))
        self.assertTrue(patched.startswith(japanese))
        self.assertNotIn('old English', patched)
        self.assertIn('MSG("ger"),MSG("fra"))', patched)
        self.assertIn('0x03,0x01,0x00,0x00,0x04,0x08,', patched)

    def test_hash_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.c"
            path.write_text("changed source")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                prepare._checked(path, prepare.MESSAGE_SHA)

    def test_source_symlink_refuses_even_when_bytes_match(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original, link = root / 'original.c', root / 'linked.c'
            original.write_text('protected source')
            link.symlink_to(original)
            digest = hashlib.sha256(original.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, 'symlink'):
                prepare._checked(link, digest)
            self.assertEqual(original.read_text(), 'protected source')

    def test_pinned_stock_source_edit_is_local_and_has_typed_quicktext(self):
        source_path = HERE.parents[1] / 'private/v3-incomplete-before-ink-fix/oot-v3/src/code/z_message.c'
        if not source_path.exists():
            self.skipTest('private restored upstream source is unavailable')
        original = source_path.read_text()
        self.assertEqual(hashlib.sha256(source_path.read_bytes()).hexdigest(), prepare.MESSAGE_SHA)
        patched = prepare.edit_source(original)
        self.assertEqual(patched.count('void Message_DrawText(PlayState* play, Gfx** gfxP)'), 1)
        self.assertIn('j = OotfaV3_QuicktextEnd(msgCtx, i);', patched)
        self.assertIn('for (j = i;; j++)', patched)  # Original non-v3 scanner retained.
        self.assertIn('OotfaV3_EndName(msgCtx, decodedBufPos)', patched)
        self.assertIn('OotfaV3_DecodeEscape(msgCtx, decodedBufPos, charTexIdx)', patched)
        self.assertIn('ootfaEscape == 1 || ootfaEscape == 3', patched)
        self.assertIn('charTexIdx += FONT_CHAR_TEX_SIZE;', patched)
        # Both wide-language functions remain byte-for-byte unchanged.
        wide_start = original.index('void Message_DrawTextWide(')
        wide_end = original.index('void Message_DrawText(', wide_start)
        self.assertIn(original[wide_start:wide_end], patched)


if __name__ == '__main__':
    unittest.main()
