"""Source tests for the 2026-10-28 reconstruction; historical cache not executed."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from ootfa.font import unpack_i4
from ootfa.messages import ICONS
from ootfa.stream import compile_stream as compile_v2
from ootfa.stream_v3 import (
    PROVENANCE, StreamError, compile_font_for_stream, compile_stream,
    corpus_fit_report, decode_stream, encode_stream, resolve_anchor_positions,
)
from test_stream import control, font_for, name, text

ROOT = Path(__file__).resolve().parents[1]


def icon(value="A"):
    return {"type": "icon", "name": value}


def positioned(result):
    return [r for r in result.records if r["type"] in {"glyph", "anchor", "stock_icon"}]


class StreamV3ReconstructionTests(unittest.TestCase):
    def test_exact_icon_wire_and_atomic_operands_roundtrip(self):
        records = [control("SFX", "0302"), control("SHIFT", "03"),
                   {"type": "stock_icon", "stock_code": 0x9F, "x": 220, "y": 16, "reserved": 0},
                   control("TEXTID", "0309"), control("END"), {"type": "padding", "data_hex": "0003"}]
        wire = b"\x12\x03\x02\x06\x03\x03\x03\x9f\xdc\x10\x00\x07\x03\x09\x02\x00\x03"
        self.assertEqual(encode_stream(records), wire)
        self.assertEqual(decode_stream(wire), records)
        for code, label in ICONS.items():
            if label == 'D_PAD':
                continue  # USA1.0 has no texture for this unused codec value.
            record = {"type": "stock_icon", "stock_code": code, "x": 224, "y": 0, "reserved": 0}
            self.assertEqual(encode_stream([record, control("END")])[:3], bytes((3, 3, code)))

    def test_invalid_icon_descriptor_and_truncation_refused(self):
        record = {"type": "stock_icon", "stock_code": 0x9F, "x": 0, "y": 0, "reserved": 0}
        for changes in ({"stock_code": 0x9E}, {"stock_code": 0xAB}, {"stock_code": 0xAC}, {"stock_code": True},
                        {"reserved": 1}, {"x": 225}, {"y": 81}):
            with self.subTest(changes=changes), self.assertRaises(StreamError):
                encode_stream([{**record, **changes}, control("END")])
        for wire in (b"\x03\x03\x9f", b"\x03\x03\xab\x00\x00\x00\x02",
                     b"\x03\x03\x9f\x00\x00\x01\x02", b"\x12\x03"):
            with self.subTest(wire=wire), self.assertRaises(StreamError):
                decode_stream(wire)

    def test_duplicate_icons_reveal_in_logical_order_and_cache_resets_per_page(self):
        source = [text("a"), icon(), text("b"), icon(), control("BOX_BREAK"), icon("B"), control("END")]
        result = compile_stream(source, ["سلام ", " دنیا "], font_for("سلام دنیا"))
        self.assertEqual([p["stock_texture_slots_upper_bound"] for p in result.report["pages"]], [2, 1])
        self.assertEqual([r["logical_index"] for r in positioned(result) if r["page"] == 0],
                         sorted(r["logical_index"] for r in positioned(result) if r["page"] == 0))
        icons = [r for r in positioned(result) if r["type"] == "stock_icon"]
        self.assertEqual([r["name"] for r in icons], ["A", "A", "B"])
        self.assertEqual(result.report["pages"][1]["decoded_bytes_upper_bound"], 2)
        self.assertFalse(result.report["native_runtime_validated"])

    def test_shift_retains_control_bytes_without_legacy_indent(self):
        source = [control("SHIFT", "03"), text("a"), control("COLOR", "41"),
                  text("b"), control("SHIFT", "09"), control("NEWLINE"), text("c"), control("END")]
        font = font_for("بب دنیا")
        first = compile_stream(source, ["ب", "ب", "دنیا"], font)
        changed = deepcopy(source)
        changed[0]["args_hex"], changed[4]["args_hex"] = "ff", "00"
        second = compile_stream(changed, ["ب", "ب", "دنیا"], font)
        self.assertEqual(positioned(first), positioned(second))
        self.assertEqual([r for r in first.records if r["type"] == "control"],
                         [r for r in source if r["type"] == "control"])
        self.assertEqual(first.report["source_shifts"], ["03", "09"])
        with self.assertRaises(StreamError):
            compile_v2(source, ["ب", "ب", "دنیا"], font)

    def test_item_rectangles_source_controls_and_reading_area(self):
        for value, rectangle in (("03", (16, 8, 32, 52)), ("66", (18, 12, 24, 46))):
            source = [control("UNSKIPPABLE"), control("ITEM_ICON", value), text("a"),
                      control("NEWLINE"), text("b"), control("END")]
            result = compile_stream(source, ["بب", "ب"], font_for("بب"))
            art = result.report["pages"][0]["item_icons"][0]
            self.assertEqual(tuple(art[k] for k in ("x", "y", "width", "reserved_left")), rectangle)
            self.assertTrue(all(r["x"] >= rectangle[-1] for r in positioned(result)))
            self.assertEqual(result.report["pages"][0]["stock_texture_slots_upper_bound"], 0)
            self.assertEqual([r for r in result.records if r["type"] == "control"],
                             [r for r in source if r["type"] == "control"])
        with self.assertRaisesRegex(StreamError, "exceeds 188px"):
            compile_stream([control("ITEM_ICON", "03"), text("a"), control("END")],
                           ["ب" * 48], font_for("ب"))

    def test_late_or_duplicate_item_art_refused_using_source_cursor(self):
        prefixes = [[text("a")], [control("SHIFT", "03")], [control("NEWLINE")],
                    [icon()], [name()], [control("ITEM_ICON", "03")]]
        for prefix in prefixes:
            source = prefix + [control("ITEM_ICON", "03"), text("b"), control("END")]
            # Supply a full logical-token translation while retaining source metadata.
            tokens = deepcopy(source)
            for token in tokens:
                if token["type"] == "text":
                    token["text"] = ""
            with self.subTest(prefix=prefix), self.assertRaises(StreamError) as raised:
                compile_stream(source, tokens, font_for("ب"))
            self.assertEqual(raised.exception.report["unsupported"], ["ITEM_ICON_LAYOUT"])
        with self.assertRaises(StreamError):
            compile_stream([text(""), control("ITEM_ICON", "03"), control("END")], ["ب"], font_for("ب"))

    def test_item_exclusion_resets_on_actual_page_break(self):
        source = [control("ITEM_ICON", "03"), text("a"), control("BOX_BREAK"),
                  control("ITEM_ICON", "66"), text("b"), control("BOX_BREAK_DELAYED", "03"),
                  text("c"), control("END")]
        result = compile_stream(source, ["ب", "ب", "ب"], font_for("ب"))
        self.assertEqual([p["reserved_left"] for p in result.report["pages"]], [52, 46, 0])

    def test_custom_overhang_clears_both_sides_of_name_and_icon(self):
        font = font_for("j", advance=3)
        glyph = next(g for g in font["glyphs"] if g["character"] == "j")
        glyph.update(texture_shift_x=1, ink_bbox=[0, 2, 5, 14])
        for atom in (icon(), name()):
            for before in (True, False):
                source = ([text("j"), atom] if before else [atom, text("j")]) + [control("END")]
                result = compile_stream(source, ["j"], font)
                records = positioned(result)
                g = next(r for r in records if r["type"] == "glyph")
                a = next(r for r in records if r["type"] != "glyph")
                extent = 16 if a["type"] == "stock_icon" else 120
                self.assertTrue(g["x"] + 5 <= a["x"] or a["x"] + extent <= g["x"])
                self.assertLessEqual(max(g["x"] + 5, a["x"] + extent), 240)
                if a["type"] == "anchor":
                    for occupied in (0, 8, 120):
                        resolved = resolve_anchor_positions(result.records, {a["run_id"]: occupied}, font_metadata=font)
                        self.assertTrue(all(r["x"] <= 240 for r in resolved if "x" in r))

    def test_real_i4_j_pixels_clear_name_after_shrink(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "font"
            font = compile_font_for_stream(ROOT / "assets/fonts/Vazirmatn-Regular.ttf", output, ["j A"])
            glyph = next(g for g in font["glyphs"] if g["character"] == "j")
            pixels = (output / "glyphs.i4").read_bytes()[glyph["offset"]:glyph["offset"] + 128]
            # Independent oracle: decode the actual quantized texture, not advance.
            box = unpack_i4(pixels).getbbox()
            self.assertEqual(list(box), glyph["ink_bbox"])
            self.assertGreater(glyph["texture_shift_x"], 0)
            for source in ([text("j"), name(), control("END")], [name(), text("j"), control("END")]):
                result = compile_stream(source, ["j"], font)
                for actual in (6, 8, 10, 120):
                    resolved = resolve_anchor_positions(result.records, {0: actual}, font_metadata=font)
                    g = next(r for r in resolved if r["type"] == "glyph")
                    a = next(r for r in resolved if r["type"] == "anchor")
                    self.assertTrue(g["x"] + box[2] <= a["x"] or a["x"] + actual <= g["x"] + box[0])

    def test_actual_right_edge_checked_beyond_origin(self):
        font = font_for("T")
        glyph = next(g for g in font["glyphs"] if g["character"] == "T")
        glyph.update(ink_bbox=[1, 2, 8, 11], advance=9)
        good = [{"type": "glyph", "glyph_index": glyph["index"], "x": 232, "y": 0}, control("END")]
        resolve_anchor_positions(good, {}, font_metadata=font)
        bad = deepcopy(good)
        bad[0]["x"] = 233
        with self.assertRaisesRegex(StreamError, "Actual ink"):
            resolve_anchor_positions(bad, {}, font_metadata=font)

    def test_multiple_names_and_icons_compose_from_original_positions(self):
        source = [name(), text("a"), control("NEWLINE"), name(), text("b"), icon(), control("END")]
        font = font_for("j", advance=3)
        font["glyphs"][next(i for i, g in enumerate(font["glyphs"]) if g["character"] == "j")].update(
            texture_shift_x=1, ink_bbox=[0, 2, 5, 14])
        result = compile_stream(source, ["j", "j"], font)
        before = deepcopy(result.records)
        first = resolve_anchor_positions(result.records, {0: 8, 1: 10}, font_metadata=font)
        second = resolve_anchor_positions(result.records, {0: 8, 1: 10}, font_metadata=font)
        self.assertEqual(first, second)
        self.assertEqual(result.records, before)

    def test_two_same_line_shrinks_use_original_visual_order_once(self):
        font = font_for("j", advance=3)
        glyph = next(g for g in font["glyphs"] if g["character"] == "j")
        records = [{"type": "glyph", "glyph_index": glyph["index"], "x": 10, "y": 0},
                   {"type": "anchor", "run_id": 0, "reserved_width": 60, "x": 70, "y": 0},
                   {"type": "stock_icon", "stock_code": 0x9F, "x": 40, "y": 0},
                   {"type": "glyph", "glyph_index": glyph["index"], "x": 135, "y": 0},
                   {"type": "anchor", "run_id": 1, "reserved_width": 60, "x": 150, "y": 0}]
        result = resolve_anchor_positions(records, {0: 10, 1: 20}, font_metadata=font)
        self.assertEqual([r["x"] for r in result], [100, 160, 130, 175, 190])

    def test_refusals_keep_choice_dynamic_cluster_and_skeleton_guards(self):
        for source in ([control("TWO_CHOICE"), text("a"), control("END")],
                       [{"type": "insert", "name": "TIME"}, text("a"), control("END")],
                       [control("BACKGROUND", "030201"), text("a"), control("END")]):
            with self.subTest(source=source), self.assertRaises(StreamError) as raised:
                compile_stream(source, ["ب"], font_for("ب"))
            self.assertEqual(raised.exception.report["status"], "unsupported")
        with self.assertRaisesRegex(StreamError, "Unsupported logical character"):
            compile_stream([text("a"), control("END")], ["بُ"], font_for("ب"))
        with self.assertRaisesRegex(StreamError, "changed an atomic"):
            compile_stream([icon(), control("END")], [icon("B"), control("END")], font_for("ب"))

    def test_raw_limit_is_whole_message_and_wrap_does_not_invent_pages(self):
        source = [text("a"), control("BOX_BREAK"), text("b"), control("END")]
        with self.assertRaisesRegex(StreamError, "raw bytes"):
            compile_stream(source, ["ب" * 110, "ب" * 110], font_for("ب", advance=1))
        source = [text("a"), control("EVENT"), control("END")]
        result = compile_stream(source, ["بب بب بب بب بب بب"], font_for("ب", advance=4), width=24, auto_wrap=True)
        self.assertFalse(any(r.get("name") == "BOX_BREAK" for r in result.records))
        self.assertEqual([r["name"] for r in result.records if r["type"] == "control"][-2:], ["EVENT", "END"])

    def test_fit_report_preserves_explicit_untranslated_state(self):
        catalog = {"entries": [{"id": "0x0001", "source_tokens": [control("END")],
                                 "translation_tokens": [control("END")]},
                                {"id": "0x0002", "source_tokens": [control("END")], "translation_tokens": None}]}
        report = corpus_fit_report(catalog, font_for("ب"))
        self.assertEqual(report["compiled"], 1)
        self.assertEqual(report["results"][1]["status"], "skipped-internal-or-untranslated")
        self.assertEqual(report["provenance"], PROVENANCE)

    @unittest.skipUnless((ROOT / "private/native-stream-v3/example-shift-000F/stream.bin").exists(), "private historical examples optional")
    def test_preserved_historical_examples_decode_and_reencode_without_changes(self):
        for directory in sorted((ROOT / "private/native-stream-v3").glob("example-*")):
            wire = (directory / "stream.bin").read_bytes()
            self.assertEqual(encode_stream(decode_stream(wire)), wire)
            saved = json.loads((directory / "stream.json").read_text())
            self.assertEqual(encode_stream(saved["records"]), wire)
            self.assertEqual(saved["data_hex"], wire.hex())


if __name__ == "__main__":
    unittest.main()
