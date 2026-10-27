import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageFont

from ootfa.font import FONT_SHA256
from ootfa.ui_font import (SOURCE_REVISION, UITextureError, compile_catalog, pack_ia8, pack_ia16,
                           rasterize_text, unpack_ia8, unpack_ia16, validate_entry)


ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"


def label(identifier="file_select.yes", target="بله"):
    definitions = {
        "file_select.yes": ("gFileSelYesButtonENGTex", "ia16", 64),
        "file_select.copy": ("gFileSelCopyButtonENGTex", "ia16", 64),
        "options.sound": ("gFileSelSOUNDENGTex", "ia8", 64),
        "name_entry.name": ("gFileSelNameENGTex", "ia8", 56),
    }
    symbol, fmt, width = definitions[identifier]
    return {"id": identifier, "group": identifier.split(".")[0], "target": target,
            "active_label": True, "status": "draft", "implemented": False,
            "source_basis": "source_identifier_and_callsite",
            "render": {"kind": "texture", "format": fmt, "width": width, "height": 16},
            "source_refs": [{"path": "assets/xml/textures/title_static.xml", "asset_file": "title_static", "symbol": symbol}]}


def catalog(entries):
    return {"format": "ootfa-ui-labels-v1", "language": "fa-IR", "source_revision": SOURCE_REVISION,
            "target_version": "ntsc-1.0", "target_region": "US", "entries": entries}


class IAEncodingTests(unittest.TestCase):
    def test_exact_channel_and_nibble_order_with_transparent_intensity(self):
        image = Image.frombytes("LA", (4, 1), bytes([0, 255, 17, 238, 238, 17, 255, 0]))
        self.assertEqual(pack_ia8(image), bytes.fromhex("0f 1e e1 f0"))
        self.assertEqual(pack_ia16(image), bytes.fromhex("00 ff 11 ee ee 11 ff 00"))
        self.assertEqual(unpack_ia8(bytes.fromhex("0f 1e e1 f0"), (4, 1)).tobytes(), image.tobytes())
        self.assertEqual(unpack_ia16(bytes.fromhex("00 ff 11 ee ee 11 ff 00"), (4, 1)).tobytes(), image.tobytes())

    def test_alpha_quantization_thresholds_and_no_premultiplication(self):
        image = Image.frombytes("LA", (4, 1), bytes([255, 8, 255, 9, 255, 127, 255, 128]))
        self.assertEqual(pack_ia8(image), bytes.fromhex("f0 f1 f7 f8"))
        self.assertEqual(unpack_ia8(pack_ia8(image), image.size).tobytes(),
                         bytes([255, 0, 255, 17, 255, 119, 255, 136]))
        self.assertEqual(pack_ia16(image), image.tobytes())

    def test_truncated_buffers_and_invalid_dimensions_refuse(self):
        for decoder, data in ((unpack_ia8, b"\xff"), (unpack_ia16, b"\xff\xff")):
            with self.assertRaisesRegex(ValueError, "size mismatch"):
                decoder(data, (2, 1))
            for dimensions in ((0, 1), (True, 1), (1, -1)):
                with self.assertRaises(ValueError):
                    decoder(data, dimensions)


class UIRasterTests(unittest.TestCase):
    def test_contextual_shaping_and_runs_reach_rasterizer(self):
        image, metrics = rasterize_text("سلام ۱۲۳ Z", (160, 32), FONT, padding=2)
        self.assertTrue(metrics["visual"].startswith("Z ۱۲۳ "))
        self.assertIn("\ufee1\ufe8e\ufee0\ufeb3", metrics["visual"])
        self.assertEqual(metrics["logical"], "سلام ۱۲۳ Z")
        self.assertEqual(image.mode, "LA")
        self.assertEqual(image.size, (160, 32))
        _, joined = rasterize_text("بب", (64, 32), FONT)
        _, separated = rasterize_text("ب‌ب", (64, 32), FONT)
        self.assertEqual(joined["visual"], "\ufe90\ufe91")
        self.assertEqual(separated["visual"], "\ufe8f\ufe8f")

    def test_exact_ink_preserved_without_scaling_and_with_padding(self):
        image, metrics = rasterize_text("سلام", (100, 32), FONT, font_size=14, padding=3, align="right")
        alpha = image.getchannel("A")
        bounds = alpha.getbbox()
        self.assertEqual(bounds[2], image.width - 3)
        self.assertGreaterEqual(bounds[0], 3)
        self.assertGreaterEqual(bounds[1], 3)
        self.assertLessEqual(bounds[3], image.height - 3)
        self.assertFalse(metrics["rescaled"])
        self.assertTrue(any(0 < value < 255 for value in alpha.tobytes()))
        self.assertEqual(set(image.getchannel("L").tobytes()), {255})
        font = ImageFont.truetype(str(FONT), 14, layout_engine=ImageFont.Layout.BASIC)
        mask = font.getmask(metrics["visual"], mode="L")
        independent = Image.frombytes("L", mask.size, bytes(mask))
        self.assertEqual(alpha.crop(bounds).tobytes(), independent.crop(independent.getbbox()).tobytes())

    def test_fixed_size_refuses_then_explicit_range_selects_largest_fit(self):
        with self.assertRaises(UITextureError) as failure:
            rasterize_text("تأیید", (44, 16), FONT, font_size=14)
        self.assertEqual(failure.exception.code, "fit")
        self.assertEqual(len(failure.exception.details["attempts"]), 1)
        image, metrics = rasterize_text("تأیید", (44, 16), FONT, font_size=14, min_font_size=10)
        self.assertLess(metrics["font_size"], 14)
        self.assertTrue(metrics["attempts"][-1]["fits"])
        self.assertTrue(all(not trial["fits"] for trial in metrics["attempts"][:-1]))
        self.assertEqual(image.size, (44, 16))
        with self.assertRaises(UITextureError) as impossible:
            rasterize_text("سلام" * 20, (8, 16), FONT, font_size=14, min_font_size=10)
        self.assertEqual(impossible.exception.code, "fit")
        self.assertEqual([trial["font_size"] for trial in impossible.exception.details["attempts"]], [14, 13, 12, 11, 10])

    def test_marks_controls_missing_glyphs_and_pre_shaped_input_refuse(self):
        for text, code in (("خانهٔ", "combining_marks"), ("پُر", "combining_marks"), ("سلام\nنام", "text_controls"),
                           ("سلام \U0001F984", "missing_glyph"), ("\ufe8f", "already_shaped")):
            with self.subTest(text=text):
                with self.assertRaises(UITextureError) as failure:
                    rasterize_text(text, (128, 32), FONT)
                self.assertEqual(failure.exception.code, code)

    def test_modified_font_and_unreadable_fit_floor_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "changed.ttf"
            path.write_bytes(b"not the pinned font")
            with self.assertRaises(UITextureError) as failure:
                rasterize_text("نام", (64, 32), path)
            self.assertEqual(failure.exception.code, "font_pin")
        for options in ({"min_font_size": 7}, {"font_size": 10, "min_font_size": 11}, {"padding": 0}):
            with self.assertRaises(ValueError):
                rasterize_text("نام", (64, 32), FONT, **options)


class CatalogUITextureTests(unittest.TestCase):
    def test_decoded_png_binary_hashes_and_catalog_font_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(catalog([label(), label("options.sound", "صدا")]), ensure_ascii=False))
            output = root / "new"
            manifest = compile_catalog(source, FONT, output, font_size=14, min_font_size=10)
            self.assertEqual(manifest["summary"], {"selected": 2, "generated": 2, "refused": 0, "refusal_reasons": {}})
            self.assertFalse(manifest["rom_modified"])
            self.assertFalse(manifest["implemented"])
            self.assertEqual(manifest["font_sha256"], FONT_SHA256)
            self.assertEqual(manifest["catalog_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(json.loads((output / "manifest.json").read_text()), manifest)
            for entry in manifest["entries"]:
                packed = (output / entry["binary"]["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(packed).hexdigest(), entry["binary"]["sha256"])
                render = entry["render"]
                decode = unpack_ia8 if render["format"] == "ia8" else unpack_ia16
                expected = decode(packed, (render["width"], render["height"]))
                with Image.open(output / entry["png"]["path"]) as png:
                    self.assertEqual(png.convert("LA").tobytes(), expected.tobytes())
                    self.assertEqual(png.size, (render["width"], render["height"]))
                self.assertEqual(entry["metrics"]["raster_ink_bbox"], entry["encoded_ink_bbox"])
            marker = output / "keep.txt"
            marker.write_text("unchanged")
            with self.assertRaisesRegex(ValueError, "existing artifacts"):
                compile_catalog(source, FONT, output)
            self.assertEqual(marker.read_text(), "unchanged")

    def test_art_composites_inactive_and_changed_geometry_produce_no_texture(self):
        controller, backspace = label(), label()
        controller["id"], controller["group"] = "file_select.controls", "file_select"
        backspace["id"], backspace["group"] = "name_entry.backspace", "name_entry"
        composite = label("file_select.copy")
        composite["source_refs"][0]["related_symbols"] = ["otherTex"]
        inactive = label("name_entry.name")
        inactive["active_label"] = False
        geometry = label("options.sound")
        geometry["render"]["width"] = 128
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "catalog.json"
            source.write_text(json.dumps(catalog([controller, backspace, composite, inactive, geometry])))
            result = compile_catalog(source, FONT, root / "new")
            self.assertEqual(result["summary"]["generated"], 0)
            self.assertEqual(result["summary"]["refusal_reasons"],
                             {"composite": 1, "geometry": 1, "inactive_or_uncertain": 1, "scope": 2})
            self.assertEqual({path.name for path in (root / "new").iterdir()}, {"manifest.json", "fit-report.json"})

    def test_single_asset_identity_and_active_certainty_are_required(self):
        for mutate in (lambda e: e.pop("active_label"),
                       lambda e: e["source_refs"][0].update(symbol="otherTex"),
                       lambda e: e["source_refs"].append(copy.deepcopy(e["source_refs"][0])),
                       lambda e: e["render"].update(kind="ordered_font_glyphs")):
            entry = label()
            mutate(entry)
            with self.assertRaises(UITextureError):
                validate_entry(entry)

    def test_invalid_pin_duplicate_and_pathlike_ids_fail_before_output(self):
        for mutate in (lambda c: c.update(source_revision="not-pinned"),
                       lambda c: c["entries"].append(copy.deepcopy(c["entries"][0])),
                       lambda c: c["entries"][0].update(id="../escape")):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                data = catalog([label()])
                mutate(data)
                source = root / "catalog.json"
                source.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    compile_catalog(source, FONT, root / "new")
                self.assertFalse((root / "new").exists())


if __name__ == "__main__":
    unittest.main()
