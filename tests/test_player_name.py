import random
import unittest
from ootfa import player_name as name


class PlayerNameTests(unittest.TestCase):
    def test_fixed_contract_and_all_letters(self):
        self.assertEqual(len(name.IDS), 103)
        self.assertEqual(len(name.PERSIAN_ALPHABET), 32)
        self.assertEqual(name.encode("ا").hex(), "f004000000000000")
        self.assertEqual(name.encode("", allow_empty=True), b"\xf0" + bytes(7))
        for char in name.IDS[1:]:
            self.assertEqual(name.decode(name.encode(char, allow_empty=True)), char)
        self.assertEqual(name.decode(name.encode("ابپتثجچح")), "ابپتثجچح")
        self.assertEqual(name.decode(name.encode("عليك")), "علیک")

    def test_exact_legacy_preservation(self):
        cases = [bytes([0xAB, 0xC5, 0, 0xDF, 0xDF, 0xDF, 0xDF, 0xDF]),
                 bytes([0x81, 0x87, 0x61, 0xDF, 0xDF, 0xDF, 0xDF, 0xDF]),
                 bytes([0x3E, 0xDF, 0xDF, 0xDF, 0xDF, 0xDF, 0xDF, 0xDF])]
        for raw in cases:
            original = raw[:]
            self.assertIsNone(name.decode(raw))
            self.assertIsNone(name.shape(raw))
            self.assertEqual(raw, original)
        for first in range(0xEC):
            self.assertIsNone(name.decode(bytes([first]) + bytes(7)))

    def test_malformed_and_policy(self):
        for raw in (b"", bytes(7), bytes(9), b"\xf0" + b"\xff" * 7):
            with self.assertRaises(name.PlayerNameError):
                name.decode(raw)
        malformed = bytes([0xF0]) + ((2 << 49) | (3 << 35)).to_bytes(7, "big")
        with self.assertRaises(name.PlayerNameError):
            name.decode(malformed)
        for text in ("", "   ", "\u200c", "ع\u200dلی", "عَلِی", "123456789", "🙂"):
            with self.assertRaises(name.PlayerNameError):
                name.encode(text)
        self.assertEqual(name.decode(name.encode(" ی\u200cک ")), " ی\u200cک ")

    def test_contextual_yeh_and_kaf(self):
        cases = {"ی": [0], "یب": [2, 1], "بی": [2, 1], "بیب": [2, 3, 1],
                 "ی\u200cی": [0, 0], "ی ی": [0, 0, 0]}
        for text, forms in cases.items():
            run = name.shape(text)
            logical = sorted(run.glyphs, key=lambda glyph: glyph.logical_index)
            self.assertEqual([g.form for g in logical], forms)
        self.assertEqual(tuple(map(ord, name.contextual_forms("ی"))), (0xFBFC, 0xFBFD, 0xFBFE, 0xFBFF))
        self.assertEqual(tuple(map(ord, name.contextual_forms("ک"))), (0xFB8E, 0xFB8F, 0xFB90, 0xFB91))

    def test_mixed_names_keep_ascii_runs(self):
        for text, expected in (("علیK8", "K8یلع"), ("K8علی", "یلعK8"), ("fTj", "fTj"),
                               ("ع A1 ی", "ی A1 ع")):
            run = name.shape(text)
            self.assertEqual("".join(name.IDS[g.id] for g in run.glyphs), expected)
        self.assertEqual(name.shape("ی\u200cی").count, 2)

    def test_logical_insertion_cursor(self):
        self.assertEqual([name.cursor_x("علی", i) for i in range(4)], [24, 16, 8, 0])
        self.assertEqual([name.cursor_x("fTj", i) for i in range(4)], [0, 8, 16, 24])
        self.assertEqual([name.cursor_x("A B", i) for i in range(4)], [0, 8, 16, 24])
        self.assertEqual([name.cursor_x("ی\u200cی", i) for i in range(4)], [16, 8, 8, 0])
        self.assertEqual(name.cursor_x("", 0), 0)
        with self.assertRaises(name.PlayerNameError):
            name.cursor_x("علی", 4)

    def test_roundtrip_random_and_extreme_ids(self):
        rng = random.Random(8312)
        for _ in range(3000):
            ids = tuple(rng.randrange(1, len(name.IDS)) for _ in range(rng.randrange(9)))
            raw = name.encode_ids(ids)
            self.assertEqual(len(raw), 8)
            self.assertEqual(name.decode_ids(raw), ids)
        for id_ in range(1, 103):
            self.assertEqual(name.decode_ids(name.encode_ids((id_,) * 8)), (id_,) * 8)


if __name__ == "__main__":
    unittest.main()
