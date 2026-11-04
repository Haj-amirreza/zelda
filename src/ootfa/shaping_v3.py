"""Bounded Arabic base-plus-mark clusters for the unchanged glyph-index wire.

Authoring strings are never NFC-composed or stripped. Each Arabic base and up to
 two supported marks spends one reveal step. Joining ignores marks, ZWNJ blocks
joining, and bidi permutes whole clusters. Ligature substitution is disabled.
The v2 shaper and all completed assets remain unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
import unicodedata

from bidi import algorithm as bidi
from arabic_reshaper.letters import LETTERS_ARABIC
from .shaping_v2 import (ContextualForms, JOINERS, PERSIAN_ALPHABET, _forms_for,
                         base_glyphs, contextual_forms)

POLICY = "ootfa-persian-cluster-shaping-v3"
PROVENANCE = "explicit-v2-joining-whole-cluster-python-bidi-0.6.11"
SUPPORTED_MARKS = frozenset("\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0653\u0654\u0655")
MAX_MARKS = 2
_NORMALIZE = str.maketrans({"ك": "ک", "ي": "ی", "ى": "ی"})


@dataclass(frozen=True)
class LogicalGlyph:
    character: str
    source_index: int
    reveal_order: int


def normalize_persian(text: str) -> str:
    """Retain the exact mark spelling/order; only v2 Persian letter aliases map."""
    if not isinstance(text, str):
        raise ValueError("Expected logical Persian text")
    return text.translate(_NORMALIZE)


def _mark_base(char: str) -> bool:
    return char == "\u0640" or (unicodedata.category(char).startswith("L") and
                                "ARABIC" in unicodedata.name(char, ""))


def logical_clusters(text: str) -> list[tuple[str, int]]:
    """Return authoring clusters, including hidden joiners, with source offsets.

    A mark at a token/control boundary cannot attach backwards across it.
    Unsupported marks, duplicate marks and mark-only clusters fail closed.
    """
    result = []
    for index, char in enumerate(normalize_persian(text)):
        category = unicodedata.category(char)
        if category.startswith("M"):
            if char not in SUPPORTED_MARKS:
                raise ValueError(f"Unsupported combining mark U+{ord(char):04X}")
            if not result or not _mark_base(result[-1][0][0]):
                raise ValueError("Combining mark requires an Arabic base in the same text token")
            cluster, offset = result[-1]
            if len(cluster) - 1 >= MAX_MARKS or char in cluster[1:]:
                raise ValueError("Combining cluster exceeds bounded distinct-mark policy")
            result[-1] = (cluster + char, offset)
            continue
        if (category in {"Cc", "Zl", "Zp", "Cs"} or
                (category == "Cf" and char not in JOINERS) or char == "\ufffd"):
            raise ValueError("Expected one logical line without game, bidi or newline controls")
        if 0xFB50 <= ord(char) <= 0xFDFF or 0xFE70 <= ord(char) <= 0xFEFF:
            raise ValueError("Expected logical text, not Arabic presentation forms")
        result.append((char, index))
    for cluster, _ in result:
        _validate_cluster_composition(cluster)
    return result


def _validate_cluster_composition(cluster: str) -> None:
    if len(cluster) > 1 and (unicodedata.normalize("NFC", cluster) != cluster or
                            (cluster[0] in {"آ", "أ"} and "ٕ" in cluster[1:])):
        raise ValueError("Unsupported canonical-composition cluster; preserve authoring and extend shaping before use")


def validate_glyph_key(key: str) -> None:
    """Validate an atlas key (a contextual presentation base plus marks)."""
    if not isinstance(key, str) or not 1 <= len(key) <= MAX_MARKS + 1:
        raise ValueError("Expected one bounded glyph cluster")
    if unicodedata.category(key[0]).startswith("M") or key[0] in JOINERS:
        raise ValueError("Glyph cluster requires a visible base")
    if any(mark not in SUPPORTED_MARKS for mark in key[1:]) or len(set(key[1:])) != len(key[1:]):
        raise ValueError("Glyph cluster contains unsupported or duplicate marks")
    if len(key) > 1 and not _mark_base(key[0]):
        raise ValueError("Combining cluster requires an Arabic base")


def raster_source(key: str) -> str:
    """Use logical isolated bases: presentation aliases have different GPOS anchors.

    Initial/medial/final presentation forms preserve the selected join context.
    Isolated aliases use their logical base so HarfBuzz selects the correct
    mark attachment (the pinned font's alias outlines alone are insufficient).
    """
    validate_glyph_key(key)
    if len(key) > 1:
        for base in LETTERS_ARABIC:
            if _forms_for(base)[0] == key[0]:
                source = base + key[1:]
                _validate_cluster_composition(source)
                return source
    if len(key) > 1:
        for base in LETTERS_ARABIC:
            if key[0] in _forms_for(base):
                _validate_cluster_composition(base + key[1:])
                break
    return key


def logical_glyphs(text: str) -> list[LogicalGlyph]:
    clusters = logical_clusters(text)
    forms = [_forms_for(cluster[0]) for cluster, _ in clusters]
    result = []
    for index, (cluster, source_index) in enumerate(clusters):
        if cluster in JOINERS:
            continue
        own = forms[index]
        before = bool(index and own[3] and forms[index - 1][1])
        after = bool(index + 1 < len(forms) and own[1] and forms[index + 1][3])
        form = 2 if before and after else 3 if before else 1 if after else 0
        result.append(LogicalGlyph((own[form] or own[0]) + cluster[1:], source_index, len(result)))
    return result


def visual_glyphs(text: str) -> list[tuple[str, int]]:
    glyphs = logical_glyphs(text)
    storage = bidi.get_empty_storage()
    storage["base_level"], storage["base_dir"] = 1, "R"
    bidi.get_embedding_levels("".join(g.character[0] for g in glyphs), storage)
    for char, glyph in zip(storage["chars"], glyphs):
        char["logical_index"] = glyph.reveal_order
        char["marks"] = glyph.character[1:]
    bidi.explicit_embed_and_overrides(storage)
    bidi.resolve_weak_types(storage)
    bidi.resolve_neutral_types(storage, False)
    bidi.resolve_implicit_levels(storage, False)
    bidi.reorder_resolved_levels(storage, False)
    bidi.apply_mirroring(storage, False)
    return [(c["ch"] + c["marks"], c["logical_index"]) for c in storage["chars"]]


def visual_line(text: str) -> str:
    return "".join(c for c, _ in visual_glyphs(text))


def cluster_glyph_bank(text: str) -> set[str]:
    """Include all contexts for marked bases, so word wrapping stays supported."""
    keys = {key for key, _ in visual_glyphs(text)}
    for cluster, _ in logical_clusters(text):
        if len(cluster) > 1:
            keys.update(form + cluster[1:] for form in _forms_for(cluster[0]) if form)
    return keys
