import json
from pathlib import Path
import tempfile
import unittest

from PIL import ImageFont

from ootfa.font import compile_font as legacy_compile_font, unpack_i4
from ootfa.font_profile_v2 import compile_font, compile_font_for_stream, rasterize_cell, strengthen_i4
from ootfa.shaping_v2 import base_glyphs, contextual_forms
from ootfa.ui_font import _missing_glyphs

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"


class FontProfileV2Tests(unittest.TestCase):
    def test_every_nibble_keeps_support_order_and_full_coverage(self):
        packed = bytes(range(256))
        self.assertEqual(strengthen_i4(packed, 1.0), packed)
        for gamma in (0.5, 0.65, 0.8):
            actual = strengthen_i4(packed, gamma)
            levels = []
            for old, new in zip(packed, actual):
                for source, target in ((old >> 4, new >> 4), (old & 15, new & 15)):
                    self.assertEqual(source != 0, target != 0)
                    self.assertGreaterEqual(target, source)
                    if source == 15:
                        self.assertEqual(target, 15)
            for value in range(16):
                levels.append(strengthen_i4(bytes([value]), gamma)[0] & 15)
            self.assertEqual(levels, sorted(levels))
        for invalid in (0.49, 1.01, float("nan"), float("inf"), True, "0.8"):
            with self.assertRaises(ValueError):
                strengthen_i4(b"", invalid)

    def test_actual_size_metrics_support_and_dots_survive(self):
        lines = ["ی یب بی بیب می‌کنی؟", "بالاخره بیدار شدی!", "".join(map(chr, range(32, 127)))]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            legacy = legacy_compile_font(FONT, root / "legacy", lines)
            regular = compile_font(FONT, root / "regular", lines, coverage_gamma=1.0)
            stronger = compile_font(FONT, root / "stronger", lines, coverage_gamma=0.8)
            self.assertEqual((regular["pixel_size"], regular["baseline"]), (12, 11))
            self.assertEqual(regular["glyphs"], stronger["glyphs"])
            self.assertEqual(regular["size_attempts"][:2], [
                {"pixel_size": 14, "height": 20, "width": 19, "fits": False},
                {"pixel_size": 13, "height": 17, "width": 17, "fits": False}])
            old_entries = {g["character"]: g for g in legacy["glyphs"]}
            old_bytes = (root / "legacy/glyphs.i4").read_bytes()
            regular_bytes = (root / "regular/glyphs.i4").read_bytes()
            strong_bytes = (root / "stronger/glyphs.i4").read_bytes()
            changes = 0
            for entry in regular["glyphs"]:
                offset = entry["offset"]
                source = regular_bytes[offset:offset + 128]
                target = strong_bytes[offset:offset + 128]
                self.assertEqual(bytes(p != 0 for p in unpack_i4(source).tobytes()),
                                 bytes(p != 0 for p in unpack_i4(target).tobytes()))
                changes += source != target
                old = old_entries.get(entry["character"])
                if old is not None:
                    self.assertEqual(source, old_bytes[old["offset"]:old["offset"] + 128])
                    for field in ("advance", "texture_shift_x", "ink_bbox"):
                        self.assertEqual(entry[field], old[field])
            self.assertGreater(changes, 100)
            forms = contextual_forms("ی")
            for char in (forms.initial, forms.medial):
                entry = next(g for g in regular["glyphs"] if g["character"] == char)
                cell = unpack_i4(regular_bytes[entry["offset"]:entry["offset"] + 128])
                # Both dotted initial/medial yeh have ink below the baseline.
                self.assertIsNotNone(cell.crop((0, 12, 16, 16)).getbbox())
            self.assertEqual(json.loads((root / "stronger/font.json").read_text()), stronger)

    def test_missing_presentation_alias_is_repaired_not_rendered_notdef(self):
        data = FONT.read_bytes()
        self.assertEqual(_missing_glyphs(data, "\ufba4"), ["U+FBA4"])
        self.assertEqual(contextual_forms("ۀ").isolated, "ۀ")
        self.assertEqual(_missing_glyphs(data, "".join(base_glyphs())), [])
        with tempfile.TemporaryDirectory() as directory:
            meta = compile_font_for_stream(FONT, Path(directory), ["بالاخره بیدار شدی!", "ۀ بۀ"])
            self.assertEqual(meta["pixel_size"], 12)
            with self.assertRaisesRegex(ValueError, "lacks glyphs"):
                compile_font(FONT, Path(directory), ["\U0001F680"])

    def test_no_clipping_rescaling_or_unpinned_font(self):
        font = ImageFont.truetype(str(FONT), 13, layout_engine=ImageFont.Layout.BASIC)
        with self.assertRaisesRegex(ValueError, "bounds"):
            rasterize_cell(font, "ﺲ", 12)
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / "bad.ttf"
            bad.write_bytes(b"untrusted font")
            with self.assertRaisesRegex(ValueError, "checksum"):
                compile_font(bad, Path(directory), ["بیب"])
            with self.assertRaisesRegex(ValueError, "Combining"):
                compile_font(FONT, Path(directory), ["بِی"])


if __name__ == "__main__":
    unittest.main()
