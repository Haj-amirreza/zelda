"""Versioned, logical-index-preserving Persian shaping for 16px glyph cells.

This opt-in module leaves the v0.7 authoring pipeline unchanged. Context forms
come from the pinned arabic-reshaper 3.0.1 Unicode presentation-form table; the
joining decision is made explicitly, then python-bidi 0.6.11 only permutes the
result. One visible character remains one reveal step: ligatures are deliberately
not substituted. Combining marks require cluster positioning and are refused.

This is Persian authoring normalization: Arabic yeh, alef maksura and kaf become
Persian yeh/kaf. It is not an Arabic text transliterator. ZWNJ blocks joining;
ZWJ requests joining without drawing a character or spending a reveal step.
"""
from __future__ import annotations

from dataclasses import dataclass
import unicodedata

from arabic_reshaper.letters import LETTERS_ARABIC
from bidi import algorithm as bidi

POLICY = "ootfa-persian-shaping-v2"
PROVENANCE = "explicit-joining-from-arabic-reshaper-3.0.1-table-python-bidi-0.6.11"
PERSIAN_ALPHABET = "اآأإؤئءبپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیةۀ"
JOINERS = frozenset(("\u200c", "\u200d"))
_NORMALIZE = str.maketrans({"ك": "ک", "ي": "ی", "ى": "ی"})


def _forms_for(char: str) -> tuple[str, str, str, str]:
    forms = LETTERS_ARABIC.get(char, (char, "", "", ""))
    # The pinned Vazirmatn cmap omits FBA4, although it contains 06C0 and its
    # connected FBA5. HarfBuzz uses 06C0 for isolated heh-with-yeh-above. Using
    # FBA4 here silently produced .notdef in the legacy base atlas.
    if char == "ۀ":
        return (char, forms[1], forms[2], forms[3])
    return forms


@dataclass(frozen=True)
class ContextualForms:
    """Forms and joining capabilities, in logical right-to-left text order."""

    isolated: str
    initial: str | None
    medial: str | None
    final: str | None

    @property
    def joins_before(self) -> bool:
        """Can connect to the preceding logical letter (on its right)."""
        return self.final is not None

    @property
    def joins_after(self) -> bool:
        """Can connect to the following logical letter (on its left)."""
        return self.initial is not None


@dataclass(frozen=True)
class LogicalGlyph:
    character: str
    source_index: int
    reveal_order: int


def normalize_persian(text: str) -> str:
    if not isinstance(text, str):
        raise ValueError("Expected logical Persian text")
    return unicodedata.normalize("NFC", text).translate(_NORMALIZE)


def contextual_forms(letter: str) -> ContextualForms:
    """Return canonical Persian forms; nonjoining printable chars stay literal."""
    canonical = normalize_persian(letter)
    if len(canonical) != 1 or canonical in JOINERS:
        raise ValueError("Expected one visible logical character")
    _validate(canonical)
    forms = _forms_for(canonical)
    return ContextualForms(forms[0], forms[1] or None, forms[2] or None, forms[3] or None)


def _validate(text: str) -> None:
    for char in text:
        category = unicodedata.category(char)
        if category in {"Cc", "Zl", "Zp", "Cs"} or (category == "Cf" and char not in JOINERS):
            raise ValueError("Expected one logical line without game, bidi or newline controls")
        if category in {"Mn", "Mc", "Me"}:
            raise ValueError("Combining marks need cluster positioning; the one-glyph stream refuses them")
        if 0xFB50 <= ord(char) <= 0xFDFF or 0xFE70 <= ord(char) <= 0xFEFF:
            raise ValueError("Expected logical text, not Arabic presentation forms")


def logical_glyphs(text: str) -> list[LogicalGlyph]:
    """Shape in logical order, keeping normalized source index and dense reveal."""
    logical = normalize_persian(text)
    _validate(logical)
    # ZWJ has dual-joining forms in the Unicode-derived table. ZWNJ and all
    # ordinary nonletters lack them, so they form a boundary in either direction.
    forms = [_forms_for(c) for c in logical]
    result = []
    for index, char in enumerate(logical):
        if char in JOINERS:
            continue
        own = forms[index]
        before = bool(index and own[3] and forms[index - 1][1])
        after = bool(index + 1 < len(forms) and own[1] and forms[index + 1][3])
        form = 2 if before and after else 3 if before else 1 if after else 0
        result.append(LogicalGlyph(own[form] or own[0], index, len(result)))
    return result


def visual_glyphs(text: str) -> list[tuple[str, int]]:
    """Return visual LTR storage order with logical, dense reveal indices.

    Hidden joining controls have already served their shaping purpose. Carry
    indices through bidi itself, rather than looking up repeated characters.
    Latin, digits and U+FFFC game-icon placeholders retain the bidi permutation.
    """
    glyphs = logical_glyphs(text)
    storage = bidi.get_empty_storage()
    storage["base_level"], storage["base_dir"] = 1, "R"
    bidi.get_embedding_levels("".join(g.character for g in glyphs), storage)
    for char, glyph in zip(storage["chars"], glyphs):
        char["logical_index"] = glyph.reveal_order
    bidi.explicit_embed_and_overrides(storage)
    bidi.resolve_weak_types(storage)
    bidi.resolve_neutral_types(storage, False)
    bidi.resolve_implicit_levels(storage, False)
    bidi.reorder_resolved_levels(storage, False)
    bidi.apply_mirroring(storage, False)
    return [(c["ch"], c["logical_index"]) for c in storage["chars"]]


def visual_line(text: str) -> str:
    return "".join(c for c, _ in visual_glyphs(text))


def base_glyphs() -> set[str]:
    glyphs = set(" 0123456789۰۱۲۳۴۵۶۷۸۹.,:;!?-()/+٪،؛؟«»…")
    for letter in PERSIAN_ALPHABET:
        forms = contextual_forms(letter)
        glyphs.update(form for form in (forms.isolated, forms.initial, forms.medial, forms.final) if form)
    return glyphs
