"""Versioned logical Persian names in the original eight-byte NTSC save field.

F0 is outside the stock NTSC filename alphabet (00..EB, space DF). The other
56 bits contain eight seven-bit IDs, most significant first. Zero only pads the
tail. No Unicode or contextual presentation form is stored. Legacy names are
never rewritten. This is an NTSC contract, not a PAL filename migration tool.
"""
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping, Sequence
from arabic_reshaper.letters import LETTERS_ARABIC

MARKER = 0xF0
CAPACITY = 8
PERSIAN_ALPHABET = "ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی"
IDS = ("", " ", *PERSIAN_ALPHABET, "آ", "\u200c", *"0123456789",
       *"ABCDEFGHIJKLMNOPQRSTUVWXYZ", *"abcdefghijklmnopqrstuvwxyz", "-", ".", "ء", "ؤ", "ئ")
ID_BY_CHAR = {char: index for index, char in enumerate(IDS) if char}
ISOLATED, FINAL, INITIAL, MEDIAL = range(4)
FORM_TABLE_INDICES = (0, 3, 1, 2)
ZWNJ = 35


class PlayerNameError(ValueError):
    pass


def normalize_name(text: str) -> str:
    """Canonicalize Arabic kaf/yeh; ZWJ and combining marks are unsupported.

    ZWNJ consumes one of the eight logical positions and blocks joining. ZWJ
    is rejected because forced joining is not part of this bounded name ABI.
    Spaces retain their exact positions and also block joining.
    """
    if not isinstance(text, str):
        raise PlayerNameError("Name must be a Unicode string")
    if "\u200d" in text:
        raise PlayerNameError("ZWJ is unsupported; use ordinary Persian letters or ZWNJ")
    return text.translate(str.maketrans({"ي": "ی", "ك": "ک"}))


def confirmable(text: str) -> bool:
    return any(char not in {" ", "\u200c"} for char in text)


def encode_ids(ids: Sequence[int], *, allow_empty: bool = True) -> bytes:
    if len(ids) > CAPACITY or any(type(i) is not int or not 1 <= i < len(IDS) for i in ids):
        raise PlayerNameError("Name needs at most eight valid nonzero logical IDs")
    if not allow_empty and not confirmable("".join(IDS[i] for i in ids)):
        raise PlayerNameError("Name needs a visible character")
    value = 0
    for index in range(CAPACITY):
        value = (value << 7) | (ids[index] if index < len(ids) else 0)
    return bytes([MARKER]) + value.to_bytes(7, "big")


def encode(text: str, *, allow_empty: bool = False) -> bytes:
    normalized = normalize_name(text)
    try:
        ids = tuple(ID_BY_CHAR[char] for char in normalized)
    except KeyError as error:
        raise PlayerNameError(f"Unsupported name character U+{ord(error.args[0]):04X}") from error
    return encode_ids(ids, allow_empty=allow_empty)


def decode_ids(raw: bytes) -> tuple[int, ...] | None:
    if len(raw) != 8:
        raise PlayerNameError("Saved name must contain exactly eight bytes")
    if raw[0] != MARKER:
        return None
    value = int.from_bytes(raw[1:], "big")
    ids = tuple((value >> (7 * (7 - i))) & 127 for i in range(8))
    end = next((i for i, item in enumerate(ids) if item == 0), 8)
    if any(item >= len(IDS) for item in ids) or any(ids[end:]):
        raise PlayerNameError("Malformed tagged name: invalid ID or nonzero data after padding")
    return ids[:end]


def decode(raw: bytes) -> str | None:
    ids = decode_ids(raw)
    return None if ids is None else "".join(IDS[i] for i in ids)


def contextual_forms(char: str) -> tuple[str, str, str, str]:
    forms = LETTERS_ARABIC.get(char)
    return tuple((forms[i] or forms[0]) for i in FORM_TABLE_INDICES) if forms else (char,) * 4


def joining(id_: int) -> int:
    forms = LETTERS_ARABIC.get(IDS[id_])
    return (bool(forms[3]) + 2 * bool(forms[1])) if forms else 0


def direction(id_: int) -> int:
    if 2 <= id_ <= 34 or id_ >= 100:
        return 0
    if 36 <= id_ <= 97:
        return 1
    return -1


def resolved_direction(ids: Sequence[int], index: int) -> int:
    current = direction(ids[index])
    if current >= 0:
        return current
    left = next((direction(i) for i in reversed(ids[:index]) if direction(i) >= 0), 0)
    right = next((direction(i) for i in ids[index + 1:] if direction(i) >= 0), 0)
    return left if left == right else 0


@dataclass(frozen=True)
class NameGlyph:
    logical_index: int
    id: int
    form: int
    code: int
    x: int
    advance: int


@dataclass(frozen=True)
class NameRun:
    glyphs: tuple[NameGlyph, ...]
    width: int

    @property
    def count(self) -> int:
        return len(self.glyphs)


def shape(raw_or_text: bytes | str, advances=None) -> NameRun | None:
    """Bounded RTL name layout, with each ASCII letter/digit run kept LTR.

    Spaces, dot and dash resolve to a shared neighboring strong direction;
    otherwise they use RTL. Explicit bidi controls are outside the alphabet.
    ``advances`` is either a 103x4 table or a mapping keyed by (id, form).
    """
    raw = encode(raw_or_text, allow_empty=True) if isinstance(raw_or_text, str) else raw_or_text
    ids = decode_ids(raw)
    if ids is None:
        return None
    forms = []
    directions = []
    for index, id_ in enumerate(ids):
        before = index > 0 and bool(joining(ids[index - 1]) & 2) and bool(joining(id_) & 1)
        after = index + 1 < len(ids) and bool(joining(id_) & 2) and bool(joining(ids[index + 1]) & 1)
        forms.append(int(before) + 2 * int(after))
        directions.append(resolved_direction(ids, index))
    indices = []
    end = len(ids)
    while end:
        start = end - 1
        while start and directions[start - 1] == directions[end - 1]:
            start -= 1
        indices.extend(range(start, end) if directions[start] else reversed(range(start, end)))
        end = start
    glyphs = []
    width = 0
    for index in indices:
        id_, form = ids[index], forms[index]
        if id_ == ZWNJ:
            continue
        advance = (8 if advances is None else advances[(id_, form)] if isinstance(advances, Mapping)
                   else advances[id_][form])
        if type(advance) is not int or not 0 <= advance <= 16:
            raise PlayerNameError("Name glyph advance must be an integer from zero to sixteen")
        glyphs.append(NameGlyph(index, id_, form, id_ * 4 + form, width, advance))
        width += advance
    return NameRun(tuple(glyphs), width)


def cursor_x(raw_or_text: bytes | str, cursor: int, advances=None) -> int | None:
    """Insertion boundary in pen coordinates, before a following logical glyph.

    At a bidi boundary this chooses the following run's leading edge. ZWNJ
    shares the next visible boundary. The insertion end follows the final
    logical glyph, including when that glyph belongs to an ASCII run.
    """
    raw = encode(raw_or_text, allow_empty=True) if isinstance(raw_or_text, str) else raw_or_text
    ids = decode_ids(raw)
    if ids is None:
        return None
    if type(cursor) is not int or not 0 <= cursor <= len(ids):
        raise PlayerNameError("Logical cursor is outside the saved name")
    run = shape(raw, advances)
    next_glyph = min((g for g in run.glyphs if g.logical_index >= cursor),
                     key=lambda g: g.logical_index, default=None)
    previous = max((g for g in run.glyphs if g.logical_index < cursor),
                   key=lambda g: g.logical_index, default=None)
    if next_glyph:
        return next_glyph.x + (0 if resolved_direction(ids, next_glyph.logical_index) else next_glyph.advance)
    if previous:
        return previous.x + (previous.advance if resolved_direction(ids, previous.logical_index) else 0)
    return 0
