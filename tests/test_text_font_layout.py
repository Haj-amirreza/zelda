import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from ootfa.font import compile_font, pack_i4, unpack_i4
from ootfa.layout import compile_layout
from ootfa.text import normalize_persian, visual_glyphs, visual_line


ROOT = Path(__file__).resolve().parents[1]


class PersianTests(unittest.TestCase):
    def test_normalization_preserves_zwnj(self):
        self.assertEqual(normalize_persian("كي می‌روم"), "کی می‌روم")

    def test_contextual_shaping_not_plain_reversal(self):
        visual = visual_line("سلام")
        self.assertNotEqual(visual, "سلام"[::-1])
        self.assertTrue(all(ord(c) >= 0xFB50 for c in visual))
        self.assertEqual(len(visual), 4)  # No lam-alef ligature in this format.

    def test_rtl_reveal_and_latin_number_runs(self):
        pairs = visual_glyphs("سلام 123 A")
        self.assertEqual("".join(c for c, _ in pairs), visual_line("سلام 123 A"))
        self.assertIn("123", "".join(c for c, _ in pairs))
        first = next(i for i, (_, logical) in enumerate(pairs) if logical == 0)
        self.assertEqual(first, len(pairs) - 1)  # First Persian letter at right.
        indices = [index for _, index in pairs]
        self.assertEqual(sorted(indices), list(range(len(pairs))))

    def test_mirroring_and_zwnj(self):
        for text in ("(لینک) ۱۲۳", "می‌روم", "بله        خیر", "", "های‌رول"):
            self.assertEqual("".join(c for c, _ in visual_glyphs(text)), visual_line(text))
            indices = [i for _, i in visual_glyphs(text)]
            self.assertEqual(sorted(indices), list(range(len(indices))))

    def test_control_sequences_are_rejected(self):
        for text in ("لینک\x0f", "نام\nبعدی", "\u202eabc", "abc\u2067x\u2069", "x\u2028y", "x\u2029y", "x\u200fy"):
            with self.assertRaises(ValueError):
                visual_line(text)


class FontLayoutTests(unittest.TestCase):
    def test_i4_nibble_order_and_roundtrip(self):
        image = Image.frombytes("L", (4, 1), bytes([0, 17, 238, 255]))
        self.assertEqual(pack_i4(image), b"\x01\xef")
        self.assertEqual(unpack_i4(b"\x01\xef", (4, 1)).tobytes(), image.tobytes())

    def test_font_and_native_layout(self):
        lines = ["سلام 123", "لینک"]
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            meta = compile_font(ROOT / "assets/fonts/Vazirmatn-Regular.ttf", out, lines)
            layout = compile_layout(meta, lines, out)
            self.assertEqual((out / "glyphs.i4").stat().st_size, 128 * meta["glyph_count"])
            self.assertGreater(meta["glyph_count"], 139)  # Expansion actually needed.
            self.assertFalse(meta["native_rom_ready"])
            self.assertEqual(json.loads((out / "layout.json").read_text()), layout)
            records = layout["glyphs"]
            first = next(record for record in records if record["reveal_order"] == 0)
            self.assertGreater(first["x"], records[0]["x"])
            self.assertIn(24, {record["y"] for record in records})
            self.assertEqual(layout["cluster_count"], len(records))
            self.assertTrue((out / "preview.png").is_file())
            with self.assertRaisesRegex(ValueError, "exceeds"):
                compile_layout(meta, ["سلام 123" * 100], out)
            with self.assertRaisesRegex(ValueError, "exceeds"):
                compile_layout(meta, ["4"], out, width=7)

    def test_font_refuses_modified_binary_and_diacritics(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            bad = out / "not-font.ttf"
            bad.write_bytes(b"not a font")
            with self.assertRaises(ValueError):
                compile_font(bad, out, ["سلام"])
            with self.assertRaisesRegex(ValueError, "Combining"):
                compile_font(ROOT / "assets/fonts/Vazirmatn-Regular.ttf", out, ["بِ"])


if __name__ == "__main__":
    unittest.main()
