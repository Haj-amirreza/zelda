"""Bounded, typed Persian message-stream v2 compiler (experimental).

Wire format, agreed with ``native/oot_stream_v2``: escape 03, subtype 01,
glyph-id big-endian u16, x u8, y u8; or escape 03, subtype 02, page-local
run-id u8, x u8, y u8, reserved-width u8, immediately before a stock insert.
Coordinates are relative to (40, R_TEXTBOX_Y + 8). Both records are six bytes.
Static glyphs occur in *logical* order; their coordinates express visual order.
The stock control bytes and their binary operands remain atomic and ordered.

Implemented: ordinary/colored text, shaping across style boundaries, per-line
bidi, explicit pages/newlines, optional word wrapping within an existing line,
and bounded LTR NAME anchors. Other inserts, icons, choices, SHIFT, BACKGROUND
and OCARINA are explicitly refused by the compiler. The low-level codec can
round-trip their stock tokens, but this is not a claim of runtime support.
No extra page is ever invented. Compilation is not game/emulator validation.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import math
from pathlib import Path
import re
import unicodedata

from .font import compile_font
from .messages import CONTROLS, DYNAMIC_INSERTS, decode_message, encode_message
from .text import base_glyphs, normalize_persian, visual_glyphs, visual_line

ESCAPE = 0x03
GLYPH = 0x01
ANCHOR = 0x02
RECORD_BYTES = 6
RAW_LIMIT = 1280
DECODED_LIMIT = 200
FONT_CACHE_LIMIT = 120
MAX_ANCHORS = 8
NAME_RESERVED_WIDTH = 120  # Eight stock W glyphs, 15px each at scale 100%.
MAX_X = 255
MAX_Y = 80
FORMAT = "ootfa-message-stream-v2"
_JOINERS = {"\u200c", "\u200d"}
_UNSUPPORTED_CONTROLS = {"SHIFT", "ITEM_ICON", "BACKGROUND", "OCARINA",
                         "TWO_CHOICE", "THREE_CHOICE"}
_CONTROL_CODES = {name: (code, width) for code, (name, width) in CONTROLS.items()}


class StreamError(ValueError):
    """A malformed stream, unsupported feature or actionable layout failure."""

    def __init__(self, message: str, report: dict | None = None):
        super().__init__(message)
        self.report = report or {"status": "refused", "reason": message}


def _bounded(value: object, minimum: int, maximum: int, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise StreamError(f"{label} must be an integer in {minimum}..{maximum}")
    return value


def _descriptor(record: dict) -> bytes:
    x = _bounded(record.get("x"), 0, MAX_X, "x")
    y = _bounded(record.get("y"), 0, MAX_Y, "y")
    if record["type"] == "glyph":
        index = _bounded(record.get("glyph_index"), 0, 65535, "glyph_index")
        return bytes((ESCAPE, GLYPH, index >> 8, index & 255, x, y))
    run = _bounded(record.get("run_id"), 0, MAX_ANCHORS - 1, "run_id")
    reserved = _bounded(record.get("reserved_width"), 1, 255, "reserved_width")
    return bytes((ESCAPE, ANCHOR, run, x, y, reserved))


def encode_stream(records: list[dict]) -> bytes:
    """Encode typed descriptors and stock tokens without interpreting operands.

    Unlike ``compile_stream``, this codec also accepts stock text/icons/unsupported
    controls for source-derived lossless round-trip checks. It does not infer
    layout or claim that an unanchored stock insert has a Persian layout.
    """
    if not isinstance(records, list):
        raise StreamError("Stream records must be a list")
    output = bytearray()
    ended = False
    padding_seen = False
    for record in records:
        if not isinstance(record, dict):
            raise StreamError("Stream records must be objects")
        kind = record.get("type")
        if ended:
            if kind != "padding" or padding_seen:
                raise StreamError("Only one padding token is allowed after END")
            # Reuse the source codec's strict hexadecimal validation.
            output.extend(encode_message([{"type": "control", "name": "END"}, record])[1:])
            padding_seen = True
        elif kind in {"glyph", "anchor"}:
            output.extend(_descriptor(record))
        elif kind == "raw":
            raise StreamError("Unknown raw bytes are not allowed in a typed stream")
        elif kind == "control" and record.get("name") == "END":
            output.extend(encode_message([record]))
            ended = True
        else:
            try:
                encoded = encode_message([record, {"type": "control", "name": "END"}])
            except ValueError as error:
                raise StreamError(str(error)) from error
            output.extend(encoded[:-1])
    if not ended:
        raise StreamError("Stream has no END terminator")
    return bytes(output)


def decode_stream(data: bytes) -> list[dict]:
    """Parse descriptors and stock controls; argument bytes cannot become escapes."""
    if not isinstance(data, bytes):
        raise StreamError("Stream data must be bytes")
    records = []
    stock = bytearray()
    offset = 0

    def flush() -> None:
        if stock:
            try:
                records.extend(decode_message(bytes(stock) + b"\x02")[:-1])
            except ValueError as error:
                raise StreamError(str(error)) from error
            stock.clear()

    while offset < len(data):
        code = data[offset]
        if code == ESCAPE:
            flush()
            if offset + RECORD_BYTES > len(data):
                raise StreamError(f"Truncated descriptor at byte {offset}")
            _, subtype, a, b, x, y = data[offset:offset + RECORD_BYTES]
            if subtype == GLYPH:
                record = {"type": "glyph", "glyph_index": (a << 8) | b, "x": x, "y": y}
            elif subtype == ANCHOR:
                record = {"type": "anchor", "run_id": a, "x": b, "y": x, "reserved_width": y}
            else:
                raise StreamError(f"Unknown descriptor subtype {subtype} at byte {offset}")
            _descriptor(record)
            records.append(record)
            offset += RECORD_BYTES
            continue
        if code in CONTROLS:
            name, width = CONTROLS[code]
            if offset + 1 + width > len(data):
                raise StreamError(f"Truncated {name} operands at byte {offset}")
            if name == "END":
                flush()
                records.append({"type": "control", "name": "END"})
                offset += 1
                if offset < len(data):
                    records.append({"type": "padding", "data_hex": data[offset:].hex()})
                return records
            stock.extend(data[offset:offset + 1 + width])
            offset += 1 + width
        else:
            stock.append(code)
            offset += 1
    raise StreamError("Stream has no END terminator")


def verify_escape_unused(catalog: dict) -> dict:
    """Prove escape availability from parsed source tokens, never raw operands."""
    entries = catalog.get("entries")
    if not isinstance(entries, list):
        raise StreamError("Catalog entries must be a list")
    collisions = []
    for entry in entries:
        tokens = entry.get("source_tokens")
        encode_message(tokens)  # Also verifies operand widths and complete source.
        if any(token["type"] == "raw" and ESCAPE in bytes.fromhex(token["data_hex"])
               for token in tokens):
            collisions.append(entry.get("id"))
    report = {"escape": ESCAPE, "parsed_messages": len(entries), "collisions": collisions,
              "available": not collisions}
    if collisions:
        raise StreamError("Escape opcode 0x03 occurs as an actual source token", report)
    return report


@dataclass
class CompiledStream:
    data: bytes
    records: list[dict]
    report: dict

    def to_dict(self) -> dict:
        return {"format": FORMAT, "data_hex": self.data.hex(),
                "records": deepcopy(self.records), "report": deepcopy(self.report)}


def _translated(source: list[dict], translation: list) -> list[dict]:
    encode_message(source)
    if not isinstance(translation, list):
        raise StreamError("Translation must be text strings or logical token objects")
    if all(isinstance(text, str) for text in translation):
        if len(translation) != sum(t["type"] == "text" for t in source):
            raise StreamError("Translation text segment count differs from source")
        tokens = deepcopy(source)
        texts = iter(translation)
        for token in tokens:
            if token["type"] == "text":
                token["text"] = next(texts)
    else:
        tokens = deepcopy(translation)
        if len(tokens) != len(source):
            raise StreamError("Translation token count differs from source")
        for original, token in zip(source, tokens):
            if original["type"] == "text":
                if not isinstance(token, dict) or token.get("type") != "text" or not isinstance(token.get("text"), str):
                    raise StreamError("Text must remain a logical text token")
            elif token != original:
                raise StreamError("Translation changed an atomic source control/icon/padding token")
    for token in tokens:
        if token["type"] == "text":
            for char in token["text"]:
                category = unicodedata.category(char)
                if (category in {"Cc", "Zl", "Zp"} or
                        (category == "Cf" and char not in _JOINERS) or
                        category.startswith("M") or char == "\ufffd" or
                        0xFB50 <= ord(char) <= 0xFDFF or 0xFE70 <= ord(char) <= 0xFEFF):
                    raise StreamError(f"Unsupported logical character U+{ord(char):04X}; remove marks/formatting or add cluster support")
    return tokens


def compile_font_for_stream(font_path: Path, output: Path, logical_lines: list[str], *, max_pixel_size: int = 14) -> dict:
    """Export existing atlas format, adding every printable ASCII saved-name glyph.

    Callers supply joined logical lines, including adjacent color fragments, so
    contextual forms are available. The normal base Persian bank is retained.
    Generated font assets should only be written to private/build directories.
    """
    # compile_font also makes a preview per input line. Select representative
    # lines adding new glyphs, so a complete corpus does not create a multi-GB
    # preview while producing exactly the same atlas character union.
    ascii_line = "".join(map(chr, range(32, 127)))
    known = base_glyphs() | set(ascii_line)
    representatives = []
    for line in logical_lines:
        glyphs = set(visual_line(line))
        if glyphs - known:
            representatives.append(line)
            known.update(glyphs)
    return compile_font(font_path, output, [*representatives, ascii_line], max_pixel_size=max_pixel_size)


def _font_index(metadata: dict) -> dict[str, dict]:
    glyphs = metadata.get("glyphs")
    if not isinstance(glyphs, list) or not glyphs:
        raise StreamError("Font metadata must contain a nonempty glyph bank")
    by_char = {}
    indices = set()
    for glyph in glyphs:
        char = glyph.get("character")
        if not isinstance(char, str) or len(char) != 1 or char in by_char:
            raise StreamError("Font bank characters must be unique Unicode characters")
        index = _bounded(glyph.get("index"), 0, 65535, "font glyph index")
        if index in indices:
            raise StreamError("Font bank indices must be unique")
        advance = glyph.get("advance")
        if (isinstance(advance, bool) or not isinstance(advance, (int, float)) or
                not math.isfinite(advance) or advance < 0 or advance > 255):
            raise StreamError("Font glyph advance must be finite and nonnegative")
        shift = glyph.get("texture_shift_x")
        _bounded(shift, 0, 16, "font texture shift")
        bbox = glyph.get("ink_bbox")
        if bbox is not None:
            if (not isinstance(bbox, (list, tuple)) or len(bbox) != 4 or
                    any(isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 16 for v in bbox) or
                    bbox[0] > bbox[2] or bbox[1] > bbox[3]):
                raise StreamError("Font ink bounds must fit a 16x16 cell")
        by_char[char] = glyph
        indices.add(index)
    # The native atlas addresses texture[index * 128], so gaps are unsafe.
    if indices != set(range(len(glyphs))):
        raise StreamError("Font bank indices must be dense from zero")
    if "glyph_count" in metadata and metadata["glyph_count"] != len(glyphs):
        raise StreamError("Font glyph_count differs from bank length")
    return by_char


def _layout(items: list[dict], font: dict[str, dict]) -> tuple[list[tuple[dict, str, int]], int, int]:
    logical = "".join(item["char"] for item in items)
    visible = [item for item in items if item["char"] not in _JOINERS]
    shaped = visual_glyphs(logical)
    if len(shaped) != len(visible) or sorted(i for _, i in shaped) != list(range(len(visible))):
        raise StreamError("Shaping did not preserve a dense one-glyph mapping; cluster support is required")
    positioned = []
    advance = 0.0
    left = right = 0
    for character, index in shaped:
        item = visible[index]
        if item["kind"] == "insert":
            placed = round(advance)
            extent = item["reserved_width"]
            left = min(left, placed)
            right = max(right, placed + extent)
        else:
            if character not in font:
                raise StreamError(f"Font bank lacks U+{ord(character):04X}; regenerate it from joined logical lines")
            glyph = font[character]
            placed = round(advance) - glyph["texture_shift_x"]
            extent = glyph["advance"]
            if glyph["ink_bbox"] is not None:
                left = min(left, placed + glyph["ink_bbox"][0])
                right = max(right, placed + glyph["ink_bbox"][2])
        positioned.append((item, character, placed))
        advance += extent
    right = max(right, round(advance))
    return positioned, right - left, right


def _wrap(items: list[dict], font: dict[str, dict], width: int, auto_wrap: bool) -> list[list[dict]]:
    if _layout(items, font)[1] <= width:
        return [items]
    if not auto_wrap:
        occupied = _layout(items, font)[1]
        raise StreamError(f"Line is {occupied}px wide, exceeds {width}px; rephrase or enable word wrapping")
    # Retain whitespace as real logical glyphs. A wrap changes layout, not text,
    # and an insertion placeholder cannot split into individual dynamic digits.
    logical = "".join(item["char"] for item in items)
    words = [items[match.start():match.end()] for match in re.finditer(r"\S+\s*|\s+", logical)]
    lines = []
    current = []
    for word in words:
        word_width = _layout(word, font)[1]
        if word_width > width:
            raise StreamError(f"Atomic word/run is {word_width}px wide, exceeds {width}px; rephrase it")
        candidate = current + word
        if current and _layout(candidate, font)[1] > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [[]]


def compile_stream(source_tokens: list[dict], translation_tokens: list,
                   font_metadata: dict, *, width: int = 240, line_height: int = 16,
                   max_lines: int = 3, auto_wrap: bool = False,
                   message_id: str | None = None) -> CompiledStream:
    """Compile one source-bound logical translation, refusing unsafe cases.

    Translation may be a list of replacement strings or a source-shaped list of
    logical tokens. Source NEWLINEs are hard line breaks. Optional word wrapping
    adds NEWLINEs within those lines, never pages; page/event/fade control order
    remains intact. NAME reserves 120px and up to eight stock texture slots.
    Every page is checked against decoded200/cache120, and the complete message
    (including original padding) against raw1280 before any bytes are returned.

    The report distinguishes supported compilation from game validation. Runtime
    NAME shortening must use ``resolve_anchor_positions``'s transform convention.
    """
    _bounded(width, 16, 240, "width")
    _bounded(line_height, 16, 40, "line_height")
    _bounded(max_lines, 1, 6, "max_lines")
    if (max_lines - 1) * line_height > MAX_Y:
        raise StreamError("Last line exceeds the descriptor's bounded Y range")
    if not isinstance(auto_wrap, bool):
        raise StreamError("auto_wrap must be boolean")
    tokens = _translated(source_tokens, translation_tokens)
    font = _font_index(font_metadata)
    report = {"format": FORMAT, "message_id": message_id, "status": "compiling",
              "game_validated": False, "width": width, "line_height": line_height,
              "limits": {"raw_bytes": RAW_LIMIT, "decoded_bytes_per_page": DECODED_LIMIT,
                         "stock_textures_per_page": FONT_CACHE_LIMIT, "anchors_per_page": MAX_ANCHORS},
              "pages": [], "unsupported": []}
    unsupported = sorted({token.get("name", token["type"]) for token in tokens
                          if token["type"] in {"raw", "icon"} or
                          (token["type"] == "control" and token["name"] in _UNSUPPORTED_CONTROLS) or
                          (token["type"] == "insert" and token["name"] != "NAME")})
    if unsupported:
        report.update(status="unsupported", unsupported=unsupported,
                      reason="Runtime/layout support required: " + ", ".join(unsupported))
        raise StreamError(report["reason"], report)

    # Sequence numbers retain all source styling/timing controls in logical order.
    pages = [{"lines": [[]], "events": []}]
    sequence = 0
    padding = None
    for token_index, token in enumerate(tokens):
        page = pages[-1]
        kind = token["type"]
        if kind == "text":
            for character in normalize_persian(token["text"]):
                item = {"kind": "glyph", "char": character, "sequence": sequence,
                        "source_token": token_index}
                page["lines"][-1].append(item)
                sequence += 1
        elif kind == "insert":
            page["lines"][-1].append({"kind": "insert", "char": "A", "sequence": sequence,
                                     "token": token, "source_token": token_index,
                                     "reserved_width": NAME_RESERVED_WIDTH})
            sequence += 1
        elif kind == "padding":
            padding = token
        else:
            page["events"].append((sequence, deepcopy(token)))
            sequence += 1
            if token["name"] == "NEWLINE":
                page["lines"].append([])
            elif token["name"] in {"BOX_BREAK", "BOX_BREAK_DELAYED"}:
                pages.append({"lines": [[]], "events": []})

    records = []
    try:
        for page_index, page in enumerate(pages):
            lines = []
            extra_newlines = []
            for hard_line in page["lines"]:
                wrapped = _wrap(hard_line, font, width, auto_wrap)
                for continuation in wrapped[1:]:
                    extra_newlines.append((continuation[0]["sequence"] - 0.5,
                                           {"type": "control", "name": "NEWLINE", "generated_wrap": True}))
                lines.extend(wrapped)
            if len(lines) > max_lines:
                raise StreamError(f"Page {page_index + 1} needs {len(lines)} lines, permits {max_lines}; rephrase without moving its page/event controls")
            events = list(page["events"]) + extra_newlines
            logical_indices = {item["sequence"]: rank for rank, item in enumerate(
                item for line in lines for item in line if item["char"] not in _JOINERS)}
            anchor_count = 0
            stock_slots = 0
            line_metrics = []
            for row, line in enumerate(lines):
                positioned, occupied, ink_right = _layout(line, font)
                line_metrics.append({"line": row, "y": row * line_height,
                                     "occupied_width": occupied, "logical_atoms": len(positioned)})
                for item, character, placed in positioned:
                    x, y = placed + width - ink_right, row * line_height
                    common = {"x": x, "y": y, "page": page_index,
                              "logical_index": logical_indices[item["sequence"]],
                              "source_token": item["source_token"]}
                    if item["kind"] == "insert":
                        if anchor_count >= MAX_ANCHORS:
                            raise StreamError(f"Page {page_index + 1} exceeds {MAX_ANCHORS} dynamic anchors")
                        record = {"type": "anchor", "run_id": anchor_count,
                                  "reserved_width": item["reserved_width"], "name": item["token"]["name"], **common}
                        anchor_count += 1
                        stock_slots += 8
                        events.extend(((item["sequence"], record),
                                       (item["sequence"] + 0.25, deepcopy(item["token"]))))
                    else:
                        record = {"type": "glyph", "glyph_index": font[character]["index"], **common}
                        events.append((item["sequence"], record))
                    _descriptor(record)
            ordered = [event for _, event in sorted(events, key=lambda event: event[0])]
            decoded_bytes = sum(1 if event["type"] == "glyph" else
                                0 if event["type"] == "anchor" else
                                8 if event["type"] == "insert" else
                                1 + _CONTROL_CODES[event["name"]][1] for event in ordered)
            # Conservative stock-control accounting can overestimate controls
            # which the original decoder consumes; it never underestimates them.
            if decoded_bytes > DECODED_LIMIT:
                raise StreamError(f"Page {page_index + 1} needs at most {decoded_bytes} decoded bytes, exceeds {DECODED_LIMIT}")
            if stock_slots > FONT_CACHE_LIMIT:
                raise StreamError(f"Page {page_index + 1} needs {stock_slots} stock textures, exceeds {FONT_CACHE_LIMIT}")
            report["pages"].append({"page": page_index, "lines": line_metrics,
                                     "glyphs": sum(e["type"] == "glyph" for e in ordered),
                                     "anchors": anchor_count, "decoded_bytes_upper_bound": decoded_bytes,
                                     "stock_texture_slots_upper_bound": stock_slots,
                                     "generated_newlines": len(extra_newlines)})
            records.extend(ordered)
        if padding is not None:
            records.append(deepcopy(padding))
        data = encode_stream(records)
        report["raw_bytes"] = len(data)
        if len(data) > RAW_LIMIT:
            raise StreamError(f"Message requires {len(data)} raw bytes, exceeds stock {RAW_LIMIT}; split/rephrase or implement page-wise ROM loads")
        report["status"] = "compiled-not-game-validated"
        return CompiledStream(data, records, report)
    except (StreamError, ValueError) as error:
        report.update(status="does-not-fit", reason=str(error))
        raise StreamError(str(error), report) from error


def resolve_anchor_positions(records: list[dict], actual_widths: dict[int, int]) -> list[dict]:
    """Reference for native shrink transforms; apply exactly once to originals.

    Pass records from one decoded page. A shorter run preserves its right edge;
    everything visually to its left moves right, independently of reveal order.
    A dynamic run also gets its own correction, once. No overlap or wrap is
    introduced, since actual widths must fit the reserved intervals.
    """
    anchors = [record for record in records if record.get("type") == "anchor"]
    if len(anchors) > MAX_ANCHORS or len({a["run_id"] for a in anchors}) != len(anchors):
        raise StreamError("Anchor ids must be unique within one bounded page")
    if set(actual_widths) != {a["run_id"] for a in anchors}:
        raise StreamError("Provide exactly one measured width for every page anchor")
    deltas = {}
    for anchor in anchors:
        _descriptor(anchor)
        actual = _bounded(actual_widths[anchor["run_id"]], 0, anchor["reserved_width"], "actual dynamic width")
        deltas[anchor["run_id"]] = anchor["reserved_width"] - actual
    result = deepcopy(records)
    for original, adjusted in zip(records, result):
        if original.get("type") not in {"glyph", "anchor"}:
            continue
        shift = sum(deltas[anchor["run_id"]] for anchor in anchors
                    if anchor["y"] == original["y"] and anchor["x"] > original["x"])
        if original["type"] == "anchor":
            shift += deltas[original["run_id"]]
            adjusted["actual_width"] = actual_widths[original["run_id"]]
        adjusted["x"] = original["x"] + shift
        if adjusted["x"] > MAX_X:
            raise StreamError("Resolved anchor/glyph coordinate exceeds descriptor bounds")
    return result


def corpus_fit_report(catalog: dict, font_metadata: dict, **options) -> dict:
    """Measure genuine compilable coverage, retaining per-message refusal reasons."""
    escape = verify_escape_unused(catalog)
    results = []
    for entry in catalog["entries"]:
        if entry.get("internal") or entry.get("translation_tokens") is None:
            results.append({"message_id": entry["id"], "status": "skipped-internal-or-untranslated"})
            continue
        try:
            stream = compile_stream(entry["source_tokens"], entry["translation_tokens"],
                                    font_metadata, message_id=entry["id"], **options)
            results.append(stream.report)
        except StreamError as error:
            results.append({**error.report, "message_id": entry["id"]})
    compiled = sum(result["status"] == "compiled-not-game-validated" for result in results)
    return {"format": "ootfa-stream-fit-report-v2", "escape_verification": escape,
            "messages": len(results), "compiled": compiled,
            "refused_or_skipped": len(results) - compiled, "results": results,
            "game_validated": False}
