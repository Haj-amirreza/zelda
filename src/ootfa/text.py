"""Offline Persian shaping for authoring; not a replacement for an RTL game renderer."""
import unicodedata

import arabic_reshaper
from bidi.algorithm import get_display
from bidi import algorithm as bidi


_RESHAPER = arabic_reshaper.ArabicReshaper(configuration={
    "delete_harakat": False,
    "support_ligatures": False,
    "shift_harakat_position": True,
})
PERSIAN_ALPHABET = "اآأإؤئءبپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیةۀى"


def normalize_persian(text: str) -> str:
    """Canonical Persian kaf/yeh, preserving ZWNJ, punctuation and line breaks."""
    return unicodedata.normalize("NFC", text).translate(str.maketrans({"ك": "ک", "ي": "ی"}))


def visual_line(text: str) -> str:
    """Return shaped visual LTR storage order, retaining numeric/Latin runs.

    Only accepts plain single-line text. Game control codes and dynamic inserts
    must be parsed separately, never reversed with this function.
    """
    if any(unicodedata.category(c) in {"Cc", "Zl", "Zp"} for c in text):
        raise ValueError("Expected a plain line without control codes/newlines")
    if any(unicodedata.category(c) == "Cf" and c not in {"\u200c", "\u200d"} for c in text):
        raise ValueError("Only Persian joining controls (ZWNJ/ZWJ) are supported")
    if any(unicodedata.bidirectional(c) in {"RLE", "RLO", "LRE", "LRO", "PDF", "LRI", "RLI", "FSI", "PDI"} for c in text):
        raise ValueError("Explicit bidi controls are not supported")
    return get_display(_RESHAPER.reshape(normalize_persian(text)), base_dir="R")


def base_glyphs() -> set[str]:
    """All contextual forms for the supported alphabet plus UI punctuation/digits."""
    glyphs = set(" 0123456789۰۱۲۳۴۵۶۷۸۹.,:;!?-()/+٪،؛؟«»…")
    for letter in PERSIAN_ALPHABET:
        for word in (letter, "ب" + letter, letter + "ب", "ب" + letter + "ب"):
            glyphs.update(_RESHAPER.reshape(word))
    return glyphs


def visual_glyphs(text: str) -> list[tuple[str, int]]:
    """Visual characters paired with their logical reveal index.

    Uses the pinned python-bidi algorithm with index metadata carried through
    its permutation. Ligatures are disabled so logical shaped characters each
    correspond to one renderable glyph. ZWNJ affects shaping but is not drawn.
    Combining marks must be rejected by the atlas compiler until supported.
    """
    visual_line(text)  # Common validation, including explicit bidi controls.
    shaped = _RESHAPER.reshape(normalize_persian(text))
    storage = bidi.get_empty_storage()
    storage["base_level"], storage["base_dir"] = 1, "R"
    bidi.get_embedding_levels(shaped, storage)
    for index, char in enumerate(storage["chars"]):
        char["logical_index"] = index
    bidi.explicit_embed_and_overrides(storage)
    bidi.resolve_weak_types(storage)
    bidi.resolve_neutral_types(storage, False)
    bidi.resolve_implicit_levels(storage, False)
    bidi.reorder_resolved_levels(storage, False)
    bidi.apply_mirroring(storage, False)
    chars = storage["chars"]
    # X9 removes joining controls from display; don't charge a hidden typewriter
    # step for those characters. Preserve the remaining logical relative order.
    dense = {index: rank for rank, index in enumerate(sorted(c["logical_index"] for c in chars))}
    return [(char["ch"], dense[char["logical_index"]]) for char in chars]
