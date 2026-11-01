import ctypes as C
import ctypes.util
import itertools
from pathlib import Path
import unittest

from ootfa import shaping_v2 as shape
from ootfa.text import visual_line as legacy_visual_line

ROOT = Path(__file__).resolve().parents[1]


class _Info(C.Structure):
    _fields_ = [(name, C.c_uint32) for name in ("codepoint", "mask", "cluster", "var1", "var2")]


class _Feature(C.Structure):
    _fields_ = [(name, C.c_uint32) for name in ("tag", "value", "start", "end")]


class HarfBuzzOracle:
    """Independent native HarfBuzz joining oracle, not arabic-reshaper output."""

    def __init__(self):
        library = ctypes.util.find_library("harfbuzz")
        if library is None:
            raise RuntimeError("Native HarfBuzz is required for the independent joining oracle")
        self.hb = hb = C.CDLL(library)
        definitions = {
            "hb_blob_create_from_file_or_fail": (C.c_void_p, [C.c_char_p]),
            "hb_face_create": (C.c_void_p, [C.c_void_p, C.c_uint]),
            "hb_font_create": (C.c_void_p, [C.c_void_p]),
            "hb_ot_font_set_funcs": (None, [C.c_void_p]),
            "hb_font_get_nominal_glyph": (C.c_int, [C.c_void_p, C.c_uint32, C.POINTER(C.c_uint32)]),
            "hb_buffer_create": (C.c_void_p, []),
            "hb_buffer_add_codepoints": (None, [C.c_void_p, C.POINTER(C.c_uint32), C.c_int, C.c_uint, C.c_int]),
            "hb_buffer_guess_segment_properties": (None, [C.c_void_p]),
            "hb_language_from_string": (C.c_void_p, [C.c_char_p, C.c_int]),
            "hb_buffer_set_language": (None, [C.c_void_p, C.c_void_p]),
            "hb_feature_from_string": (C.c_int, [C.c_char_p, C.c_int, C.POINTER(_Feature)]),
            "hb_shape": (None, [C.c_void_p, C.c_void_p, C.POINTER(_Feature), C.c_uint]),
            "hb_buffer_get_glyph_infos": (C.POINTER(_Info), [C.c_void_p, C.POINTER(C.c_uint)]),
            "hb_buffer_destroy": (None, [C.c_void_p]),
            "hb_font_destroy": (None, [C.c_void_p]),
            "hb_face_destroy": (None, [C.c_void_p]),
            "hb_blob_destroy": (None, [C.c_void_p]),
            "hb_draw_funcs_create": (C.c_void_p, []),
            "hb_draw_funcs_destroy": (None, [C.c_void_p]),
            "hb_font_draw_glyph": (None, [C.c_void_p, C.c_uint32, C.c_void_p, C.c_void_p]),
            "hb_font_get_glyph_h_advance": (C.c_int32, [C.c_void_p, C.c_uint32]),
        }
        for name, (restype, argtypes) in definitions.items():
            method = getattr(hb, name)
            method.restype, method.argtypes = restype, argtypes
        self.blob = hb.hb_blob_create_from_file_or_fail(str(ROOT / "assets/fonts/Vazirmatn-Regular.ttf").encode())
        if not self.blob:
            raise RuntimeError("HarfBuzz could not load the pinned font")
        self.face = hb.hb_face_create(self.blob, 0)
        self.font = hb.hb_font_create(self.face)
        hb.hb_ot_font_set_funcs(self.font)
        self.draw = hb.hb_draw_funcs_create()
        self.path = []
        self.callbacks = []
        self.signatures = {}
        for name, coordinates in (("move_to", 2), ("line_to", 2), ("quadratic_to", 4),
                                  ("cubic_to", 6), ("close_path", 0)):
            callback_type = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_void_p,
                                       *([C.c_float] * coordinates), C.c_void_p)
            def record(*arguments, command=name):
                self.path.append((command, *arguments[3:-1]))
            callback = callback_type(record)
            self.callbacks.append(callback)
            setter = getattr(hb, f"hb_draw_funcs_set_{name}_func")
            setter.argtypes = [C.c_void_p, callback_type, C.c_void_p, C.c_void_p]
            setter.restype = None
            setter(self.draw, callback, None, None)

    def close(self):
        self.hb.hb_draw_funcs_destroy(self.draw)
        self.hb.hb_font_destroy(self.font)
        self.hb.hb_face_destroy(self.face)
        self.hb.hb_blob_destroy(self.blob)

    def nominal(self, char):
        glyph = C.c_uint32()
        if not self.hb.hb_font_get_nominal_glyph(self.font, ord(char), C.byref(glyph)):
            raise ValueError(f"Missing U+{ord(char):04X}")
        return glyph.value

    def signature(self, glyph):
        # The pinned TTF has distinct glyph IDs for base vs presentation-form
        # isolated aliases. Compare outlines plus advance, not arbitrary IDs.
        if glyph not in self.signatures:
            self.path = []
            self.hb.hb_font_draw_glyph(self.font, glyph, self.draw, None)
            self.signatures[glyph] = (self.hb.hb_font_get_glyph_h_advance(self.font, glyph), tuple(self.path))
        return self.signatures[glyph]

    def shape(self, logical):
        hb = self.hb
        buffer = hb.hb_buffer_create()
        try:
            codepoints = (C.c_uint32 * len(logical))(*(ord(c) for c in logical))
            hb.hb_buffer_add_codepoints(buffer, codepoints, len(logical), 0, len(logical))
            hb.hb_buffer_guess_segment_properties(buffer)
            hb.hb_buffer_set_language(buffer, hb.hb_language_from_string(b"fa", -1))
            # The game stream deliberately preserves one glyph per character.
            # Disable optional/required ligatures for a like-for-like join test.
            features = (_Feature * 4)()
            for feature, value in zip(features, (b"liga=0", b"rlig=0", b"calt=0", b"clig=0")):
                self.assert_feature(hb.hb_feature_from_string(value, -1, C.byref(feature)))
            hb.hb_shape(self.font, buffer, features, len(features))
            count = C.c_uint()
            info = hb.hb_buffer_get_glyph_infos(buffer, C.byref(count))
            # Default-ignorable joiners become invisible space glyphs. They do
            # not identify a visible character and must not spend a reveal step.
            return {info[i].cluster: info[i].codepoint for i in range(count.value)
                    if logical[info[i].cluster] not in shape.JOINERS}
        finally:
            hb.hb_buffer_destroy(buffer)

    @staticmethod
    def assert_feature(result):
        if not result:
            raise RuntimeError("HarfBuzz feature parsing failed")


class ShapingV2Tests(unittest.TestCase):
    def test_exact_persian_yeh_forms_and_canonical_inputs(self):
        forms = shape.contextual_forms("ی")
        self.assertEqual((forms.isolated, forms.initial, forms.medial, forms.final),
                         ("\ufbfc", "\ufbfe", "\ufbff", "\ufbfd"))
        for alias in ("ي", "ى"):
            self.assertEqual(shape.contextual_forms(alias), forms)
            self.assertEqual(shape.visual_glyphs("ب" + alias + "ب"), shape.visual_glyphs("بیب"))
        self.assertEqual(shape.normalize_persian("كيى می‌روم"), "کیی می‌روم")
        self.assertEqual(shape.contextual_forms("ك"), shape.contextual_forms("ک"))

    def test_zwnj_and_zwj_keep_dense_reveal_and_source_indices(self):
        glyphs = shape.logical_glyphs("می‌روم")
        self.assertEqual([g.source_index for g in glyphs], [0, 1, 3, 4, 5])
        self.assertEqual([g.reveal_order for g in glyphs], list(range(5)))
        self.assertEqual(glyphs[1].character, "\ufbfd")  # Final yeh before ZWNJ.
        self.assertEqual(shape.logical_glyphs("بیب")[1].character, "\ufbff")
        self.assertEqual(shape.logical_glyphs("ب\u200d")[0].character, "\ufe91")
        self.assertEqual(shape.logical_glyphs("\u200dب")[0].character, "\ufe90")
        for text in ("ب\u200d\u200cب", "ب\u200c\u200dب", "\u200d\u200c", ""):
            pairs = shape.visual_glyphs(text)
            self.assertEqual(sorted(index for _, index in pairs), list(range(len(pairs))))

    def test_logical_order_mixed_runs_icons_and_ligature_policy(self):
        for text in ("سلام 123 A", "ب (Link 12) \ufffc ی", "بله        خیر", "های‌رول", "می‌کنی؟"):
            self.assertEqual(shape.visual_line(text), legacy_visual_line(text))
            glyphs = shape.visual_glyphs(text)
            self.assertEqual(sorted(i for _, i in glyphs), list(range(len(glyphs))))
        visual = shape.visual_line("ب (Link 123) \ufffc ی")
        self.assertIn("Link 123", visual)
        self.assertEqual(visual.count("\ufffc"), 1)
        self.assertEqual(len(shape.logical_glyphs("لا")), 2)

    def test_marks_shaped_text_and_controls_refused_before_reveal(self):
        for text in ("بِی", "ب\u0651", "\ufbfc", "x\nی", "\u202eabc", "x\u200fy", "\ud800"):
            with self.subTest(text=repr(text)), self.assertRaises(ValueError):
                shape.visual_glyphs(text)
        # NFC composes a supported letter; it is not a stray combining mark.
        self.assertEqual(shape.visual_glyphs("ا\u0653"), shape.visual_glyphs("آ"))

    def test_independent_harfbuzz_oracle_joining_all_contexts(self):
        oracle = HarfBuzzOracle()
        try:
            words = [word for letter in shape.PERSIAN_ALPHABET
                     for word in (letter, "ب" + letter, letter + "ب", "ب" + letter + "ب")]
            words += [before + "ی" + after for before, after in
                      itertools.product(shape.PERSIAN_ALPHABET, repeat=2)]
            words += ["می‌روم", "ب\u200d", "\u200dب", "ب\u200d\u200cب", "ب\u200c\u200dب",
                      "بالاخره بیدار شدی!", "را کنار سنگ بزن و بلندش کن!", "سنگ‌های جلوی خانه‌اش را جمع کنم."]
            for word in words:
                with self.subTest(logical=word):
                    expected = {index: oracle.signature(glyph)
                                for index, glyph in oracle.shape(shape.normalize_persian(word)).items()}
                    actual = {g.source_index: oracle.signature(oracle.nominal(g.character))
                              for g in shape.logical_glyphs(word)}
                    self.assertEqual(actual, expected)
        finally:
            oracle.close()


if __name__ == "__main__":
    unittest.main()
