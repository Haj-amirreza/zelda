"""Reconstructed RAQM checks using independent Pillow masks, not cached code."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont, features

from ootfa import ui_font_raqm
from ootfa.font import FONT_SHA256
from ootfa.ui_font import SOURCE_REVISION, UITextureError, pack_ia8, pack_ia16, unpack_ia8, unpack_ia16


ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"
HAVE_RAQM = all(features.check_feature(name) for name in ("raqm", "harfbuzz", "fribidi"))


def direct_mask(text, pixels=14):
    """Separate FreeType mask API, without generator positioning or scratch logic."""
    font = ImageFont.truetype(str(FONT), pixels, layout_engine=ImageFont.Layout.RAQM)
    mask = font.getmask(text, mode="L", direction="rtl", language="fa")
    image = Image.frombytes("L", mask.size, bytes(mask))
    return image.crop(image.getbbox())


def entry(identifier="file_select.no_empty_slot", text="خانهٔ خالی وجود ندارد",
          symbol="gFileSelNoEmptyFileENGTex", fmt="ia8", width=128):
    return {"id": identifier, "group": identifier.split(".")[0], "target": text,
            "active_label": True, "status": "draft", "implemented": False,
            "source_basis": "source_identifier_and_callsite",
            "render": {"kind": "texture", "format": fmt, "width": width, "height": 16},
            "source_refs": [{"path": "assets/xml/textures/title_static.xml",
                             "asset_file": "title_static", "symbol": symbol}]}


def make_catalog(entries):
    return {"format": "ootfa-ui-labels-v1", "language": "fa-IR", "source_revision": SOURCE_REVISION,
            "target_version": "ntsc-1.0", "target_region": "US", "entries": entries}


class RAQMCapabilityTests(unittest.TestCase):
    def test_missing_each_component_is_a_fatal_explicit_error(self):
        original = features.check_feature
        for missing in ("raqm", "harfbuzz", "fribidi"):
            with self.subTest(missing=missing), patch.object(
                    features, "check_feature", side_effect=lambda name: False if name == missing else original(name)):
                with self.assertRaises(UITextureError) as failure:
                    ui_font_raqm.rasterize_text("نام", (64, 32), FONT)
                self.assertEqual(failure.exception.code, "raqm_capability")
                self.assertIn(missing, failure.exception.details["missing"])

    def test_missing_engine_never_publishes_an_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(make_catalog([entry()])))
            with patch.object(features, "check_feature", return_value=False):
                with self.assertRaises(UITextureError):
                    ui_font_raqm.compile_catalog(source, FONT, root / "output")
            self.assertFalse((root / "output").exists())


@unittest.skipUnless(HAVE_RAQM, "Requires RAQM, HarfBuzz and FriBidi")
class RAQMRasterTests(unittest.TestCase):
    def test_combining_hamza_and_vowel_ink_matches_direct_cluster_renderer(self):
        for logical, unmarked in (("خانهٔ", "خانه"), ("پُر", "پر"), ("ذخیرهٔ ۱", "ذخیره ۱")):
            with self.subTest(logical=logical):
                image, metrics = ui_font_raqm.rasterize_text(logical, (160, 48), FONT)
                alpha = image.getchannel("A")
                actual = alpha.crop(alpha.getbbox())
                oracle = direct_mask(logical)
                self.assertEqual((actual.size, actual.tobytes()), (oracle.size, oracle.tobytes()))
                self.assertNotEqual(oracle.tobytes(), direct_mask(unmarked).tobytes())
                self.assertTrue(metrics["combining_marks"])
                self.assertEqual(metrics["logical"], logical)
                self.assertFalse(metrics["rescaled"])

    def test_tall_stacked_accent_is_preserved_or_refused_without_clipping(self):
        logical = "پُّ"
        oracle = direct_mask(logical)
        image, metrics = ui_font_raqm.rasterize_text(logical, (64, 64), FONT)
        alpha = image.getchannel("A")
        self.assertEqual(alpha.crop(alpha.getbbox()).tobytes(), oracle.tobytes())
        self.assertEqual(len(metrics["combining_marks"]), 2)
        with self.assertRaises(UITextureError) as failure:
            ui_font_raqm.rasterize_text(logical, (64, oracle.height + 1), FONT)
        self.assertEqual(failure.exception.code, "fit")
        self.assertFalse(failure.exception.details["attempts"][0]["fits"])

    def test_logical_rtl_latin_and_digits_are_passed_once_to_raqm(self):
        logical = "نشانه‌گیری با Z ۱۲۳"
        draw = ImageDraw.ImageDraw.text
        with patch.object(ImageDraw.ImageDraw, "text", autospec=True, side_effect=draw) as call:
            image, metrics = ui_font_raqm.rasterize_text(logical, (220, 48), FONT)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(call.call_args.args[2], logical)
        self.assertEqual(call.call_args.kwargs["direction"], "rtl")
        self.assertEqual(call.call_args.kwargs["language"], "fa")
        self.assertEqual(call.call_args.kwargs["font"].layout_engine, ImageFont.Layout.RAQM)
        alpha = image.getchannel("A")
        self.assertEqual(alpha.crop(alpha.getbbox()).tobytes(), direct_mask(logical).tobytes())
        self.assertFalse(metrics["manual_shaping"])
        self.assertFalse(metrics["manual_bidi"])

    def test_exact_size_then_explicit_fitting_and_padding(self):
        with self.assertRaises(UITextureError) as failure:
            ui_font_raqm.rasterize_text("خانهٔ خالی وجود ندارد", (128, 16), FONT)
        self.assertEqual(failure.exception.code, "fit")
        self.assertEqual(len(failure.exception.details["attempts"]), 1)
        image, metrics = ui_font_raqm.rasterize_text("خانهٔ خالی وجود ندارد", (128, 16), FONT,
                                                   min_font_size=10, align="right")
        self.assertLess(metrics["font_size"], 14)
        self.assertTrue(metrics["attempts"][-1]["fits"])
        self.assertTrue(all(not item["fits"] for item in metrics["attempts"][:-1]))
        bounds = image.getchannel("A").getbbox()
        self.assertEqual(bounds[2], image.width - 1)
        self.assertGreaterEqual(bounds[0], 1)
        self.assertGreaterEqual(bounds[1], 1)
        self.assertLessEqual(bounds[3], image.height - 1)
        self.assertEqual(set(image.getchannel("L").tobytes()), {255})

    def test_no_basic_fallback_and_no_pre_shaped_controls_or_missing_glyphs(self):
        with patch.object(ImageFont, "truetype", return_value=type("Font", (), {"layout_engine": ImageFont.Layout.BASIC})()):
            with self.assertRaises(UITextureError) as failure:
                ui_font_raqm.rasterize_text("نام", (64, 32), FONT)
            self.assertEqual(failure.exception.code, "raqm_fallback")
        for logical, code in (("\ufe8f", "already_shaped"), ("نام\nنو", "text_controls"),
                              ("نام\u202eنو", "text_controls"), ("نام\x01", "text_controls"),
                              ("نام 🦄", "missing_glyph")):
            with self.subTest(logical=logical), self.assertRaises(UITextureError) as failure:
                ui_font_raqm.rasterize_text(logical, (128, 32), FONT)
            self.assertEqual(failure.exception.code, code)

    def test_zwnj_is_not_removed_and_modified_font_refuses(self):
        joined, _ = ui_font_raqm.rasterize_text("بب", (64, 32), FONT)
        split, metrics = ui_font_raqm.rasterize_text("ب‌ب", (64, 32), FONT)
        self.assertNotEqual(joined.tobytes(), split.tobytes())
        self.assertEqual(metrics["logical"], "ب‌ب")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "changed.ttf"
            path.write_bytes(b"not the pinned font")
            with self.assertRaises(UITextureError) as failure:
                ui_font_raqm.rasterize_text("نام", (64, 32), path)
            self.assertEqual(failure.exception.code, "font_pin")


@unittest.skipUnless(HAVE_RAQM, "Requires RAQM, HarfBuzz and FriBidi")
class RAQMCatalogTests(unittest.TestCase):
    def test_all_five_unchanged_catalog_marks_survive_actual_ia_quantization(self):
        catalog = json.loads((ROOT / "translations/fa/ui-labels.json").read_text())
        identifiers = {"file_select.no_empty_slot", "file_select.used_slot",
                       "file_select.slot_1", "file_select.slot_2", "file_select.slot_3"}
        selected = [item for item in catalog["entries"] if item["id"] in identifiers]
        self.assertEqual(len(selected), 5)
        for item in selected:
            with self.subTest(id=item["id"]):
                geometry = item["render"]
                image, metrics = ui_font_raqm.rasterize_text(item["target"], (geometry["width"], geometry["height"]),
                                                           FONT, min_font_size=10)
                self.assertTrue(metrics["combining_marks"])
                size = metrics["font_size"]
                alpha = image.getchannel("A")
                self.assertEqual(alpha.crop(alpha.getbbox()).tobytes(), direct_mask(item["target"], size).tobytes())
                pack, unpack = (pack_ia8, unpack_ia8) if geometry["format"] == "ia8" else (pack_ia16, unpack_ia16)
                encoded = unpack(pack(image), image.size)
                unmarked = "".join(char for char in item["target"] if char not in {"\u0654", "\u064f"})
                plain, _ = ui_font_raqm.rasterize_text(unmarked, image.size, FONT, font_size=size)
                self.assertNotEqual(pack(image), pack(plain))
                self.assertGreater(sum(encoded.getchannel("A").tobytes()), 0)

    def test_marked_ia8_and_ia16_png_roundtrip_and_manifest_hashes(self):
        rows = [entry(), entry("file_select.slot_1", "ذخیرهٔ ۱", "gFileSelFile1ButtonENGTex", "ia16", 64)]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(make_catalog(rows), ensure_ascii=False))
            output = root / "new"
            manifest = ui_font_raqm.compile_catalog(source, FONT, output, min_font_size=10)
            self.assertEqual(manifest["summary"]["generated"], 2)
            self.assertEqual(manifest["font_sha256"], FONT_SHA256)
            self.assertFalse(manifest["rom_modified"])
            self.assertEqual(manifest["generator"]["provenance"], "reconstructed-source-2026-10-28")
            self.assertEqual(manifest["generator"]["sha256"], hashlib.sha256(Path(ui_font_raqm.__file__).read_bytes()).hexdigest())
            for row in manifest["entries"]:
                packed = (output / row["binary"]["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(packed).hexdigest(), row["binary"]["sha256"])
                geometry = row["render"]
                unpack = unpack_ia8 if geometry["format"] == "ia8" else unpack_ia16
                expected = unpack(packed, (geometry["width"], geometry["height"]))
                with Image.open(output / row["png"]["path"]) as image:
                    self.assertEqual(image.convert("LA").tobytes(), expected.tobytes())
            original = (output / "manifest.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "existing artifacts"):
                ui_font_raqm.compile_catalog(source, FONT, output)
            self.assertEqual((output / "manifest.json").read_bytes(), original)

    def test_shared_asset_policy_still_rejects_composites_and_uncertain_labels(self):
        composite, uncertain, geometry = entry(), entry("file_select.slot_1", "ذخیرهٔ ۱", "gFileSelFile1ButtonENGTex", "ia16", 64), entry("options.sound", "صدا", "gFileSelSOUNDENGTex", "ia8", 64)
        composite["source_refs"][0]["related_symbols"] = ["otherTex"]
        uncertain["active_label"] = False
        geometry["render"]["width"] = 128
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(make_catalog([composite, uncertain, geometry])))
            manifest = ui_font_raqm.compile_catalog(source, FONT, root / "out")
            self.assertEqual(manifest["summary"]["refusal_reasons"], {"composite": 1, "geometry": 1, "inactive_or_uncertain": 1})
            self.assertEqual({path.suffix for path in (root / "out").iterdir()}, {".json"})

    def test_duplicate_ids_and_invalid_options_fail_before_output(self):
        for mutate in (lambda data: data["entries"].append(copy.deepcopy(data["entries"][0])),
                       lambda data: data["entries"][0].update(id="../escape"),
                       lambda data: data.update(source_revision="not pinned")):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                data = make_catalog([entry()])
                mutate(data)
                source = root / "catalog.json"
                source.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    ui_font_raqm.compile_catalog(source, FONT, root / "out")
                self.assertFalse((root / "out").exists())
        for options in ({"font_size": True}, {"min_font_size": 7}, {"padding": 0}, {"align": "stretch"}):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / "catalog.json"
                source.write_text(json.dumps(make_catalog([entry()])))
                with self.assertRaises(ValueError):
                    ui_font_raqm.compile_catalog(source, FONT, root / "out", **options)
                self.assertFalse((root / "out").exists())

    def test_dangling_symlink_and_output_appearing_during_generation_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(make_catalog([entry()])))
            output = root / "out"
            output.symlink_to(root / "missing")
            with self.assertRaises(ValueError):
                ui_font_raqm.compile_catalog(source, FONT, output)
            self.assertTrue(output.is_symlink())
            output.unlink()
            original = ui_font_raqm.rasterize_text
            def appeared(*args, **kwargs):
                result = original(*args, **kwargs)
                output.mkdir()
                (output / "user.txt").write_text("keep")
                return result
            with patch.object(ui_font_raqm, "rasterize_text", side_effect=appeared):
                with self.assertRaisesRegex(ValueError, "appeared during generation"):
                    ui_font_raqm.compile_catalog(source, FONT, output, min_font_size=10)
            self.assertEqual((output / "user.txt").read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
