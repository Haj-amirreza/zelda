"""Meaningful codec, shaping/composition and bounded-installation checks."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from ootfa.ui_font import UITextureError
from ootfa.ui_font_raqm import rasterize_text
from ootfa.ui_textures_v2 import (catalog, pack_texture, render_label, render_save_heading,
                                 split_horizontal, stock_bytes, stock_converter,
                                 target_metadata, unpack_texture)

ROOT = Path(__file__).resolve().parents[1]
TREE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"
FONT = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"
spec = importlib.util.spec_from_file_location("ui_v08_install_test", ROOT / "native/ui_textures_v2/install.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class CodecTests(unittest.TestCase):
    def test_ia4_three_bit_intensity_one_bit_alpha_nibble_order(self):
        image = Image.new("LA", (4, 1))
        image.putdata([(0, 0), (255, 1), (128, 255), (64, 0)])
        self.assertEqual(pack_texture(image, "ia4"), bytes([0x0F, 0x94]))
        self.assertEqual(list(unpack_texture(bytes([0x0F, 0x94]), (4, 1), "ia4").getdata()),
                         [(0, 0), (255, 255), (146, 255), (73, 0)])

    def test_i4_uses_intensity_even_with_transparent_alpha(self):
        image = Image.new("LA", (2, 1))
        image.putdata([(32, 255), (240, 0)])
        self.assertEqual(pack_texture(image, "i4"), b"\x2f")
        self.assertEqual(list(unpack_texture(b"\x2f", (2, 1), "i4").getdata()), [(34, 34), (255, 255)])

    def test_stock_converter_equivalence_all_intensities_and_alpha_boundaries(self):
        converter = stock_converter(TREE)
        image = Image.new("LA", (256, 4))
        image.putdata([(i, a) for a in [0, 1, 127, 255] for i in range(256)])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gradient.png"
            image.convert("RGBA").save(path)
            for fmt in ("ia4", "i4", "ia8", "i8", "ia16"):
                with self.subTest(fmt=fmt):
                    packed = pack_texture(image, fmt)
                    self.assertEqual(stock_bytes(converter, path, fmt), packed)
                    decoded = unpack_texture(packed, image.size, fmt)
                    self.assertEqual(pack_texture(decoded, fmt), packed)
                    decoded.convert("RGBA").save(Path(tmp) / f"decoded-{fmt}.png")
                    self.assertEqual(stock_bytes(converter, Path(tmp) / f"decoded-{fmt}.png", fmt), packed)

    def test_wrong_sizes_and_odd_nibble_counts_refused(self):
        with self.assertRaises(ValueError):
            pack_texture(Image.new("L", (3, 1)), "i4")
        with self.assertRaises(ValueError):
            unpack_texture(b"\x00", (3, 1), "i4")


class CompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {e["id"]: e for e in catalog(ROOT / "translations/fa/ui-labels.json")["entries"]}

    def test_gameover_shapes_once_then_splits_horizontal(self):
        entry = self.entries["game_over.title"]
        targets = target_metadata(TREE, entry, {})
        tiles, metrics = render_label(entry, targets, FONT)
        self.assertEqual([im.size for im in tiles], [(64, 32)] * 3)
        joined = Image.new("LA", (192, 32))
        for x, tile in zip((0, 64, 128), tiles):
            joined.paste(tile, (x, 0))
        alpha = joined.getchannel("A")
        self.assertIsNotNone(alpha.crop((63, 0, 65, 32)).getbbox())
        self.assertIsNotNone(alpha.crop((127, 0, 129, 32)).getbbox())
        self.assertEqual(joined.tobytes(), b"".join(
            b"".join(tile.crop((0, y, 64, y + 1)).tobytes() for tile in tiles) for y in range(32)))
        self.assertFalse(metrics["rescaled"])
        self.assertEqual(metrics["logical"], entry["target"])
        self.assertEqual(metrics["layout_method"], "logical_text_to_raqm")
        with self.assertRaises(ValueError):
            split_horizontal(joined, [64, 64])

    def test_navi_explicit_tiny_policy_preserves_complete_ink(self):
        entry = self.entries["hud.navi"]
        tiles, metrics = render_label(entry, target_metadata(TREE, entry, {}), FONT)
        self.assertEqual(tiles[0].size, (32, 8))
        self.assertEqual(metrics["font_size"], 8)
        self.assertEqual(metrics["padding"], 0)
        self.assertEqual(metrics["raster_ink_bbox"][1::2], [0, 8])
        self.assertFalse(metrics["rescaled"])
        intensity = tiles[0].getchannel("L")
        self.assertGreater(len(set(intensity.getdata())), 2)

    def test_fit_refuses_without_silent_shrink_or_distortion(self):
        with self.assertRaises(UITextureError) as error:
            rasterize_text("جای کنونی", (64, 8), FONT, font_size=14, min_font_size=10)
        self.assertEqual(error.exception.code, "fit")
        self.assertEqual([row["font_size"] for row in error.exception.details["attempts"]], [14, 13, 12, 11, 10])

    def test_save_heading_preserves_panel_alpha_and_lower_artwork(self):
        entry = self.entries["pause_heading.save"]
        targets = target_metadata(TREE, entry, {})
        images, metrics = render_save_heading(entry, targets, FONT, TREE, {})
        with Image.open(TREE / targets[0]["pngpath"]) as source:
            source = source.convert("LA")
            self.assertEqual(images[0].getchannel("A").tobytes(), source.getchannel("A").tobytes())
            self.assertEqual(images[0].crop((0, 21, 80, 32)).tobytes(), source.crop((0, 21, 80, 32)).tobytes())
        self.assertEqual(metrics["donor_original_difference_bbox"], [23, 4, 62, 18])

    def test_catalog_xml_mismatch_refused(self):
        entry = json.loads(json.dumps(self.entries["action.16"]))
        entry["render"]["segment_offset"] = "0x4200"
        with self.assertRaisesRegex(ValueError, "geometry differ"):
            target_metadata(TREE, entry, {})


class ReadbackTests(unittest.TestCase):
    def test_verify_actual_target_and_every_unselected_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "label.ia4"
            binary.write_bytes(b"PERSIAN!")
            row = {"asset_file": "sample", "symbol": "label", "id": "action.16", "offset": 4,
                   "bytes": 8, "binary_path": str(binary),
                   "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
            previous = b"0123456789abcdef"
            actual = previous[:4] + binary.read_bytes() + previous[12:]
            result = installer.verify_segments({"sample": actual}, {"sample": previous}, [row])
            self.assertEqual(result["target_bytes"], "passed")
            with self.assertRaisesRegex(ValueError, "Unselected"):
                installer.verify_segments({"sample": b"X" + actual[1:]}, {"sample": previous}, [row])
            with self.assertRaisesRegex(ValueError, "Actual ROM"):
                installer.verify_segments({"sample": previous}, {"sample": previous}, [row])
            with self.assertRaisesRegex(ValueError, "overlaps"):
                installer.verify_segments({"sample": actual}, {"sample": previous}, [row, row])

    def test_protected_reference_tree_cannot_be_applied(self):
        with self.assertRaisesRegex(ValueError, "immutable"):
            installer.install([], TREE)


if __name__ == "__main__":
    unittest.main()
