"""Lossless, editable message tokens for Ocarina of Time's NES text format.

Control widths and the factual character map were checked against
zeldaret/oot tools/extract_text.py (MessageDecoderNES), commit
14759abf9abb4295de142cdc1452998630ea70fb. This module is an original codec;
it contains no game dialogue. Persian text remains logical Unicode in catalogs.
Encoding it into a native ROM requires the separate game-renderer integration.
"""

from __future__ import annotations

import hashlib


# Byte : (name, argument byte count). Arguments are binary, not text.
CONTROLS = {
    0x01: ("NEWLINE", 0),
    0x02: ("END", 0),
    0x04: ("BOX_BREAK", 0),
    0x05: ("COLOR", 1),
    0x06: ("SHIFT", 1),
    0x07: ("TEXTID", 2),
    0x08: ("QUICKTEXT_ENABLE", 0),
    0x09: ("QUICKTEXT_DISABLE", 0),
    0x0A: ("PERSISTENT", 0),
    0x0B: ("EVENT", 0),
    0x0C: ("BOX_BREAK_DELAYED", 1),
    0x0D: ("AWAIT_BUTTON_PRESS", 0),
    0x0E: ("FADE", 1),
    0x0F: ("NAME", 0),
    0x10: ("OCARINA", 0),
    0x11: ("FADE2", 2),
    0x12: ("SFX", 2),
    0x13: ("ITEM_ICON", 1),
    0x14: ("TEXT_SPEED", 1),
    0x15: ("BACKGROUND", 3),
    0x16: ("MARATHON_TIME", 0),
    0x17: ("RACE_TIME", 0),
    0x18: ("POINTS", 0),
    0x19: ("TOKENS", 0),
    0x1A: ("UNSKIPPABLE", 0),
    0x1B: ("TWO_CHOICE", 0),
    0x1C: ("THREE_CHOICE", 0),
    0x1D: ("FISH_INFO", 0),
    0x1E: ("HIGHSCORE", 1),
    0x1F: ("TIME", 0),
}

DYNAMIC_INSERTS = frozenset({
    "NAME", "MARATHON_TIME", "RACE_TIME", "POINTS", "TOKENS",
    "FISH_INFO", "HIGHSCORE", "TIME",
})

ACCENTS = dict(enumerate("ÀîÂÄÇÈÉÊËÏÔÖÙÛÜßàáâäçèéêëïôöùûü", 0x80))
ICONS = dict(enumerate((
    "A", "B", "C", "L", "R", "Z", "C_UP", "C_DOWN",
    "C_LEFT", "C_RIGHT", "TRIANGLE", "CONTROL_PAD", "D_PAD",
), 0x9F))

_CONTROL_BY_NAME = {name: (code, width) for code, (name, width) in CONTROLS.items()}
_ICON_BY_NAME = {name: code for code, name in ICONS.items()}
_ACCENT_BY_CHARACTER = {character: code for code, character in ACCENTS.items()}


class MessageError(ValueError):
    """Malformed native bytes or tokens that cannot be encoded losslessly."""


def decode_message(data: bytes) -> list[dict]:
    """Decode a complete raw message, including END and trailing alignment.

    Display text, button glyphs, controls, and dynamic inserts are distinct.
    Unknown bytes survive as explicit raw tokens instead of being guessed or
    dropped. An END byte inside a control's argument is never a terminator.
    """
    tokens: list[dict] = []
    text: list[str] = []
    offset = 0

    def flush_text() -> None:
        if text:
            tokens.append({"type": "text", "text": "".join(text)})
            text.clear()

    while offset < len(data):
        byte = data[offset]
        offset += 1
        if 0x20 <= byte <= 0x7E:
            text.append(chr(byte))
            continue
        if byte in ACCENTS:
            text.append(ACCENTS[byte])
            continue
        flush_text()
        if byte in CONTROLS:
            name, width = CONTROLS[byte]
            if offset + width > len(data):
                raise MessageError(f"Truncated {name} arguments at byte {offset - 1}")
            token = {"type": "insert" if name in DYNAMIC_INSERTS else "control", "name": name}
            if width:
                token["args_hex"] = data[offset:offset + width].hex()
            tokens.append(token)
            offset += width
            if name == "END":
                if offset < len(data):
                    tokens.append({"type": "padding", "data_hex": data[offset:].hex()})
                return tokens
        elif byte in ICONS:
            tokens.append({"type": "icon", "name": ICONS[byte]})
        else:
            tokens.append({"type": "raw", "data_hex": f"{byte:02x}"})
    raise MessageError("Message has no END terminator")


def _hex_bytes(token: dict, key: str) -> bytes:
    value = token.get(key, "")
    if not isinstance(value, str) or len(value) % 2:
        raise MessageError(f"{key} must contain an even number of hexadecimal digits")
    if any(character not in "0123456789abcdefABCDEF" for character in value):
        raise MessageError(f"{key} contains a non-hexadecimal character")
    return bytes.fromhex(value)


def encode_message(tokens: list[dict]) -> bytes:
    """Encode source-compatible tokens exactly, refusing unrepresentable text.

    This is a round-trip/source codec, not a Persian renderer. A Persian
    translation can be stored in a catalog but cannot be encoded by replacing
    UTF-8 bytes into the game's original English character format.
    """
    if not isinstance(tokens, list):
        raise MessageError("Message tokens must be a list")
    result = bytearray()
    ended = False
    padding_seen = False
    for token in tokens:
        if not isinstance(token, dict):
            raise MessageError("Each token must be an object")
        kind = token.get("type")
        if ended:
            if kind != "padding" or padding_seen:
                raise MessageError("Only one padding token is allowed after END")
            result.extend(_hex_bytes(token, "data_hex"))
            padding_seen = True
            continue
        if kind == "text":
            text = token.get("text")
            if not isinstance(text, str):
                raise MessageError("Text token requires a string")
            for character in text:
                if 0x20 <= ord(character) <= 0x7E:
                    result.append(ord(character))
                elif character in _ACCENT_BY_CHARACTER:
                    result.append(_ACCENT_BY_CHARACTER[character])
                else:
                    raise MessageError(
                        f"U+{ord(character):04X} is not representable in native English text; "
                        "Persian requires the game-renderer integration"
                    )
        elif kind in ("control", "insert"):
            name = token.get("name")
            if not isinstance(name, str) or name not in _CONTROL_BY_NAME:
                raise MessageError("Unknown message control name")
            expected_kind = "insert" if name in DYNAMIC_INSERTS else "control"
            if kind != expected_kind:
                raise MessageError(f"{name} must be an atomic {expected_kind} token")
            code, width = _CONTROL_BY_NAME[name]
            arguments = _hex_bytes(token, "args_hex")
            if len(arguments) != width:
                raise MessageError(f"{name} requires exactly {width} argument bytes")
            result.append(code)
            result.extend(arguments)
            ended = name == "END"
        elif kind == "icon":
            name = token.get("name")
            if not isinstance(name, str) or name not in _ICON_BY_NAME:
                raise MessageError("Unknown button icon name")
            result.append(_ICON_BY_NAME[name])
        elif kind == "raw":
            raw = _hex_bytes(token, "data_hex")
            if not raw:
                raise MessageError("Raw token cannot be empty")
            for byte in raw:
                if byte in CONTROLS or byte in ICONS or byte in ACCENTS or 0x20 <= byte <= 0x7E:
                    raise MessageError("Raw tokens may contain only unknown native bytes")
            result.extend(raw)
        else:
            raise MessageError("Unknown token type or padding before END")
    if not ended:
        raise MessageError("Message tokens have no END terminator")
    return bytes(result)


def export_catalog(records: list[dict]) -> dict:
    """Create an untranslated authoring catalog from raw extraction records.

    Each source is hashed and round-trip checked before export. Translation
    fields start empty; their existence never implies translated game content.
    Special message 0xFFFD is flagged so its native internal use is preserved.
    """
    entries = []
    seen = set()
    for record in records:
        text_id = record["id"]
        if not isinstance(text_id, str) or text_id in seen:
            raise MessageError("Catalog requires unique string message ids")
        seen.add(text_id)
        raw = _hex_bytes(record, "data_hex")
        source = decode_message(raw)
        if encode_message(source) != raw:
            raise MessageError(f"Internal round-trip failure for message {text_id}")
        entries.append({
            "id": text_id,
            "box_type": record["box_type"],
            "box_position": record["box_position"],
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_tokens": source,
            "translation_tokens": None,
            "status": "untranslated",
            "internal": text_id.upper() in ("0XFFFC", "0XFFFD"),
        })
    return {
        "format": "ootfa-catalog-v1",
        "source_language": "en",
        "target_language": "fa-IR",
        "status": "untranslated",
        "entries": entries,
    }
