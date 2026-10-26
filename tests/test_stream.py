"""Synthetic stream/compiler fixtures; source dialogue remains private."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from ootfa.messages import decode_message, encode_message
from ootfa.stream import (
    ANCHOR, ESCAPE, GLYPH, NAME_RESERVED_WIDTH, StreamError,
    compile_font_for_stream, compile_stream, corpus_fit_report, decode_stream,
    encode_stream, resolve_anchor_positions, verify_escape_unused,
)
from ootfa.text import base_glyphs, visual_glyphs


ROOT = Path(__file__).resolve().parents[1]


def control(name, args=None):
    token = {"type": "control", "name": name}
    if args is not None:
        token["args_hex"] = args
    return token


def text(value):
    return {"type": "text", "text": value}


def name():
    return {"type": "insert", "name": "NAME"}


def font_for(*lines, advance=4):
    chars = base_glyphs() | set(map(chr, range(32, 127)))
    for line in lines:
        chars.update(c for c, _ in visual_glyphs(line))
    return {"glyph_count": len(chars), "glyphs": [
        {"character": char, "index": index, "advance": advance,
         "texture_shift_x": 0, "ink_bbox": None if char == " " else [0, 0, advance, 12]}
        for index, char in enumerate(sorted(chars))]}


class StreamCodecTests(unittest.TestCase):
    def test_exact_descriptor_wire_format_and_atomic_control_operands(self):
        records = [control("SFX", "0302"), control("COLOR", "03"),
                   {"type": "glyph", "glyph_index": 0x0302, "x": 3, "y": 16},
                   {"type": "anchor", "run_id": 1, "x": 100, "y": 16, "reserved_width": 120},
                   name(), control("TEXTID", "0302"), control("END"),
                   {"type": "padding", "data_hex": "0003"}]
        expected = (b"\x12\x03\x02\x05\x03" +
                    bytes((ESCAPE, GLYPH, 3, 2, 3, 16)) +
                    bytes((ESCAPE, ANCHOR, 1, 100, 16, 120)) +
                    b"\x0f\x07\x03\x02\x02\x00\x03")
        self.assertEqual(encode_stream(records), expected)
        self.assertEqual(decode_stream(expected), records)

    def test_low_level_source_roundtrip_including_icons_and_all_control_widths(self):
        raw = (b"AB\x05\x03\x01\x06\x03\x07\x03\x02\x08\x09\x0a\x0b"
               b"\x0c\x03\x0d\x0e\x03\x0f\x10\x11\x03\x02\x12\x03\x02"
               b"\x13\x03\x14\x03\x15\x03\x02\x01\x16\x17\x18\x19\x1a"
               b"\x1b\x1c\x1d\x1e\x03\x1f\x9f\xab\x02\x00\x00")
        self.assertEqual(encode_stream(decode_stream(raw)), raw)
        self.assertEqual(encode_stream(decode_message(raw)), raw)

    def test_descriptor_truncation_unknown_subtype_and_bounds_are_refused(self):
        for raw in (b"\x03", b"\x03\x01\x00\x01\x02", b"\x03\x77\x00\x00\x00\x00\x02",
                    b"\x03\x01\x00\x01\x00\x51\x02", b"\x12\x03", b"A"):
            with self.subTest(raw=raw), self.assertRaises(StreamError):
                decode_stream(raw)
        for changes in ({"x": -1}, {"x": 256}, {"y": 81}, {"glyph_index": 65536}, {"x": True}):
            descriptor = {"type": "glyph", "glyph_index": 0, "x": 0, "y": 0, **changes}
            with self.subTest(changes=changes), self.assertRaises(StreamError):
                encode_stream([descriptor, control("END")])

    def test_escape_verification_parses_opcodes_not_operands_or_padding(self):
        catalog = {"entries": [{"id": "0x0001", "source_tokens":
                                decode_message(b"\x12\x03\x02X\x05\x03\x02\x03")}]}
        self.assertTrue(verify_escape_unused(catalog)["available"])
        catalog["entries"][0]["source_tokens"] = decode_message(b"X\x03\x02")
        with self.assertRaises(StreamError) as raised:
            verify_escape_unused(catalog)
        self.assertEqual(raised.exception.report["collisions"], ["0x0001"])

    @unittest.skipUnless((ROOT / "private/messages-catalog.json").exists(), "private source catalog is optional")
    def test_local_actual_source_corpus_roundtrips_without_copying_assets(self):
        catalog = json.loads((ROOT / "private/messages-catalog.json").read_text())
        report = verify_escape_unused(catalog)
        self.assertTrue(report["available"])
        self.assertEqual(report["parsed_messages"], len(catalog["entries"]))
        for entry in catalog["entries"]:
            raw = encode_message(entry["source_tokens"])
            self.assertEqual(encode_stream(decode_stream(raw)), raw, entry["id"])


class StreamCompilerTests(unittest.TestCase):
    def test_colors_shape_across_segments_and_preserve_logical_reveal(self):
        source = [text("a"), control("COLOR", "41"), text("b"), control("COLOR", "40"),
                  text("c"), control("END")]
        font = font_for("ببب")
        compiled = compile_stream(source, ["ب", "ب", "ب"], font)
        glyphs = [r for r in compiled.records if r["type"] == "glyph"]
        chars = {g["index"]: g["character"] for g in font["glyphs"]}
        expected = sorted(visual_glyphs("ببب"), key=lambda pair: pair[1])
        self.assertEqual([chars[g["glyph_index"]] for g in glyphs], [c for c, _ in expected])
        self.assertEqual([g["logical_index"] for g in glyphs], [0, 1, 2])
        self.assertGreater(glyphs[0]["x"], glyphs[-1]["x"])
        self.assertEqual([r for r in compiled.records if r["type"] == "control"],
                         [t for t in source if t["type"] == "control"])
        self.assertEqual(encode_stream(decode_stream(compiled.data)), compiled.data)

    def test_mixed_latin_digits_bidi_and_zwnj_dense_mapping_per_line(self):
        line = "می\u200cروم ABC 123!"
        font = font_for(line)
        compiled = compile_stream([text("X"), control("END")], [line], font)
        glyphs = [r for r in compiled.records if r["type"] == "glyph"]
        self.assertEqual([r["logical_index"] for r in glyphs], list(range(len(line) - 1)))
        logical_chars = [c for c in line if c != "\u200c"]
        latin = [r["x"] for c, r in zip(logical_chars, glyphs) if c in "ABC"]
        digits = [r["x"] for c, r in zip(logical_chars, glyphs) if c in "123"]
        self.assertEqual(latin, sorted(latin))
        self.assertEqual(digits, sorted(digits))

    def test_name_anchor_pages_and_every_original_control_remain_atomic(self):
        source = [control("UNSKIPPABLE"), control("SFX", "0302"), control("COLOR", "44"),
                  text("A"), control("QUICKTEXT_ENABLE"), name(), control("QUICKTEXT_DISABLE"),
                  text("!"), control("NEWLINE"), text("B"), control("BOX_BREAK"),
                  name(), text("C"), control("FADE", "03"), control("END"),
                  {"type": "padding", "data_hex": "000000"}]
        replacement = ["سلام، ", "!", "بیدار شو!", "، بلند شو!"]
        compiled = compile_stream(source, replacement, font_for("".join(replacement)), message_id="0x1000")
        controls = [r for r in compiled.records if r["type"] in {"control", "insert", "padding"}]
        self.assertEqual(controls, [r for r in source if r["type"] != "text"])
        anchors = [r for r in compiled.records if r["type"] == "anchor"]
        self.assertEqual([a["run_id"] for a in anchors], [0, 0])
        self.assertEqual([a["page"] for a in anchors], [0, 1])
        self.assertTrue(all(a["reserved_width"] == NAME_RESERVED_WIDTH for a in anchors))
        for index, record in enumerate(compiled.records):
            if record["type"] == "anchor":
                self.assertEqual(compiled.records[index + 1], name())
        self.assertEqual([p["stock_texture_slots_upper_bound"] for p in compiled.report["pages"]], [8, 8])
        self.assertFalse(compiled.report["game_validated"])

    def test_multiple_name_inserts_are_atomic_and_fit_reserved_ltr_intervals(self):
        source = [name(), name(), control("END")]
        compiled = compile_stream(source, [], font_for())
        anchors = [r for r in compiled.records if r["type"] == "anchor"]
        self.assertEqual(sorted(a["x"] for a in anchors), [0, 120])
        self.assertEqual(compiled.report["pages"][0]["stock_texture_slots_upper_bound"], 16)
        transformed = resolve_anchor_positions(compiled.records, {0: 120, 1: 15})
        actual = [r for r in transformed if r["type"] == "anchor"]
        self.assertEqual(sum(a["actual_width"] for a in actual), 135)
        self.assertTrue(all(a["x"] + a["actual_width"] <= 240 for a in actual))

    def test_anchor_corrections_use_original_visual_positions_once(self):
        records = [{"type": "glyph", "glyph_index": 0, "x": 5, "y": 0},
                   {"type": "anchor", "run_id": 0, "x": 80, "y": 0, "reserved_width": 40},
                   {"type": "glyph", "glyph_index": 0, "x": 130, "y": 0},
                   {"type": "anchor", "run_id": 1, "x": 170, "y": 0, "reserved_width": 40},
                   {"type": "glyph", "glyph_index": 0, "x": 230, "y": 0},
                   {"type": "glyph", "glyph_index": 0, "x": 5, "y": 16}]
        original = deepcopy(records)
        resolved = resolve_anchor_positions(records, {0: 20, 1: 30})
        self.assertEqual([r["x"] for r in resolved], [35, 110, 140, 180, 230, 5])
        self.assertEqual(records, original)
        for widths in ({0: 41, 1: 30}, {0: -1, 1: 30}, {0: 20}, {0: 20, 1: 30, 2: 0}):
            with self.subTest(widths=widths), self.assertRaises(StreamError):
                resolve_anchor_positions(records, widths)

    def test_explicit_newlines_and_word_wrap_run_bidi_on_actual_lines(self):
        source = [text("A"), control("COLOR", "41"), text("B"), control("END")]
        compiled = compile_stream(source, ["بب بب ", "بب بب بب"], font_for("بب بب"), width=24,
                                  auto_wrap=True, max_lines=3)
        self.assertEqual(len(compiled.report["pages"][0]["lines"]), 3)
        self.assertEqual(compiled.report["pages"][0]["generated_newlines"], 2)
        glyphs = [r for r in compiled.records if r["type"] == "glyph"]
        self.assertEqual([r["logical_index"] for r in glyphs], list(range(len(glyphs))))
        for y in {r["y"] for r in glyphs}:
            line = [r for r in glyphs if r["y"] == y]
            self.assertGreater(line[0]["x"], line[-1]["x"])
        with self.assertRaisesRegex(StreamError, "needs 3 lines"):
            compile_stream(source, ["بب بب ", "بب بب بب"], font_for(), width=24,
                           auto_wrap=True, max_lines=2)

    def test_unsupported_icons_choices_and_dynamic_handlers_are_explicit(self):
        unsupported = [control("TWO_CHOICE"), control("THREE_CHOICE"), control("ITEM_ICON", "03"),
                       {"type": "icon", "name": "A"}, {"type": "insert", "name": "TIME"},
                       {"type": "insert", "name": "HIGHSCORE", "args_hex": "03"},
                       control("SHIFT", "03"), control("BACKGROUND", "030201")]
        for token in unsupported:
            with self.subTest(token=token), self.assertRaises(StreamError) as raised:
                compile_stream([token, control("END")], [], font_for())
            self.assertEqual(raised.exception.report["status"], "unsupported")
            self.assertIn(token["name"], raised.exception.report["unsupported"])

    def test_source_skeleton_mutation_clusters_and_missing_glyphs_refused(self):
        source = [text("A"), control("COLOR", "40"), control("END")]
        changed = [text("سلام"), control("COLOR", "41"), control("END")]
        with self.assertRaisesRegex(StreamError, "atomic"):
            compile_stream(source, changed, font_for())
        for value in ("بَ", "ب\u202e", "ب\n", "\ufe8d", "\ufffd"):
            with self.subTest(value=value), self.assertRaises(StreamError):
                compile_stream(source, [value], font_for())
        metadata = font_for()
        for glyph in metadata["glyphs"]:
            if glyph["character"] == "X":
                glyph["character"] = "☃"
        with self.assertRaisesRegex(StreamError, "Font bank lacks"):
            compile_stream(source, ["X"], metadata)

    def test_long_word_decoded_and_raw_bounds_fail_with_fit_reports(self):
        source = [text("A"), control("END")]
        with self.assertRaisesRegex(StreamError, "Atomic word"):
            compile_stream(source, ["A" * 20], font_for(), width=40, auto_wrap=True)
        with self.assertRaises(StreamError) as raised:
            compile_stream(source, ["A" * 200], font_for(advance=1))
        self.assertEqual(raised.exception.report["status"], "does-not-fit")
        self.assertIn("decoded", str(raised.exception))
        source = [text("A"), control("BOX_BREAK"), text("B"), control("END")]
        with self.assertRaises(StreamError) as raised:
            compile_stream(source, ["A" * 180, "B" * 180], font_for(advance=1))
        self.assertGreater(raised.exception.report["raw_bytes"], 1280)
        self.assertIn("raw bytes", str(raised.exception))

    def test_corpus_fit_report_does_not_silently_mark_unsupported_as_compiled(self):
        catalog = {"entries": [
            {"id": "0x0001", "source_tokens": [text("A"), control("END")],
             "translation_tokens": [text("سلام"), control("END")]},
            {"id": "0x0002", "source_tokens": [control("TWO_CHOICE"), control("END")],
             "translation_tokens": [control("TWO_CHOICE"), control("END")]},
            {"id": "0x0003", "source_tokens": [control("END")], "translation_tokens": None}]}
        report = corpus_fit_report(catalog, font_for())
        self.assertEqual((report["messages"], report["compiled"], report["refused_or_skipped"]), (3, 1, 2))
        self.assertFalse(report["game_validated"])

    def test_font_helper_includes_entire_ascii_saved_name_bank(self):
        font_path = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"
        with tempfile.TemporaryDirectory() as temporary:
            metadata = compile_font_for_stream(font_path, Path(temporary), ["سلام"])
            characters = {glyph["character"] for glyph in metadata["glyphs"]}
            self.assertTrue(set(map(chr, range(32, 127))) <= characters)
            self.assertEqual((Path(temporary) / "glyphs.i4").stat().st_size,
                             metadata["glyph_count"] * 128)


if __name__ == "__main__":
    unittest.main()
