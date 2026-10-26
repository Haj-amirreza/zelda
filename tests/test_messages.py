"""Original synthetic codec fixtures, with no extracted game dialogue."""

import hashlib
import unittest

from ootfa.messages import (
    ACCENTS, CONTROLS, DYNAMIC_INSERTS, ICONS, MessageError,
    decode_message, encode_message, export_catalog,
)


class MessageCodecTests(unittest.TestCase):
    def test_ascii_accents_icons_and_padding(self):
        raw = b"Test " + bytes(ACCENTS) + bytes(ICONS) + b"\x02\0\0\0"
        tokens = decode_message(raw)
        self.assertEqual(tokens[0]["text"], "Test " + "".join(ACCENTS.values()))
        self.assertEqual(sum(token["type"] == "icon" for token in tokens), 13)
        self.assertEqual(tokens[-1], {"type": "padding", "data_hex": "000000"})
        self.assertEqual(encode_message(tokens), raw)

    def test_all_controls_and_dynamic_insert_types(self):
        raw = bytearray()
        for code, (name, width) in CONTROLS.items():
            if name != "END":
                raw.append(code)
                raw.extend(b"\x02" * width)  # Embedded END is an argument, not a terminator.
        raw.append(2)
        tokens = decode_message(bytes(raw))
        self.assertEqual(encode_message(tokens), raw)
        inserts = [token["name"] for token in tokens if token["type"] == "insert"]
        self.assertEqual(set(inserts), DYNAMIC_INSERTS)
        self.assertEqual(len(tokens), len(CONTROLS))

    def test_unknown_bytes_are_lossless(self):
        raw = b"\x00\x03\x7f\xac\xff\x02"
        tokens = decode_message(raw)
        self.assertTrue(all(token["type"] == "raw" for token in tokens[:-1]))
        self.assertEqual(encode_message(tokens), raw)

    def test_padding_is_never_interpreted(self):
        raw = b"\x02\x07\x02\x80\x9f\xff"
        self.assertEqual(len(decode_message(raw)), 2)
        self.assertEqual(encode_message(decode_message(raw)), raw)

    def test_rejects_missing_end_and_truncated_arguments(self):
        for raw in (b"", b"text", b"\x05", b"\x07\x02", b"\x15\0\0"):
            with self.subTest(raw=raw), self.assertRaises(MessageError):
                decode_message(raw)

    def test_rejects_non_native_text_without_lossy_replacement(self):
        with self.assertRaisesRegex(MessageError, "game-renderer"):
            encode_message([{"type": "text", "text": "سلام"}, {"type": "control", "name": "END"}])

    def test_rejects_bad_tokens(self):
        end = {"type": "control", "name": "END"}
        bad_lists = [
            [], [{"type": "text", "text": "\n"}, end],
            [{"type": "padding", "data_hex": "00"}, end],
            [{"type": "control", "name": "NAME"}, end],
            [{"type": "insert", "name": "COLOR", "args_hex": "40"}, end],
            [{"type": "control", "name": "COLOR", "args_hex": ""}, end],
            [{"type": "control", "name": "TEXTID", "args_hex": "f"}, end],
            [{"type": "control", "name": "TEXTID", "args_hex": "zzzz"}, end],
            [{"type": "control", "name": "TEXTID", "args_hex": " 00 "}, end],
            [{"type": "icon", "name": "UNKNOWN"}, end],
            [{"type": "raw", "data_hex": "02"}, end],
            [end, {"type": "text", "text": "after END"}],
            [end, {"type": "padding", "data_hex": "00"}, {"type": "padding", "data_hex": "00"}],
        ]
        for tokens in bad_lists:
            with self.subTest(tokens=tokens), self.assertRaises(MessageError):
                encode_message(tokens)

    def test_export_is_untranslated_and_hashed(self):
        raw = b"Synthetic\x0f\x02\0"
        catalog = export_catalog([
            {"id": "0x0001", "box_type": 0, "box_position": 3, "data_hex": raw.hex()},
            {"id": "0xFFFD", "box_type": 0, "box_position": 0, "data_hex": "02"},
        ])
        self.assertEqual(catalog["status"], "untranslated")
        self.assertEqual(catalog["target_language"], "fa-IR")
        entry = catalog["entries"][0]
        self.assertEqual(entry["source_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertIsNone(entry["translation_tokens"])
        self.assertFalse(entry["internal"])
        self.assertTrue(catalog["entries"][1]["internal"])
        self.assertEqual(encode_message(entry["source_tokens"]), raw)

    def test_export_refuses_duplicate_ids(self):
        record = {"id": "0x0001", "box_type": 0, "box_position": 3, "data_hex": "02"}
        with self.assertRaisesRegex(MessageError, "unique"):
            export_catalog([record, record])


if __name__ == "__main__":
    unittest.main()
