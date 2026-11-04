"""Cluster-aware v5 compiler using the unchanged bounded v4 wire protocol.

One contextual Arabic base+marks composite is one GLYPH and reveal item.
NAME, numeric inserts, colors, icons, controls and all runtime limits retain v4
semantics. This opt-in version never patches frozen modules or runtime globals.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import math

from .messages import CONTROLS, ICONS, decode_message, encode_message
from .stream import (
    ANCHOR, DECODED_LIMIT, ESCAPE, FONT_CACHE_LIMIT, GLYPH, MAX_ANCHORS,
    MAX_X, MAX_Y, NAME_RESERVED_WIDTH, RAW_LIMIT, RECORD_BYTES, StreamError,
    _bounded,
    verify_escape_unused,
)
from .shaping_v3 import logical_clusters, visual_glyphs, validate_glyph_key
from .font_profile_v3 import compile_font_for_stream
from .numeric_runs import insertion_spec, occupied_reserve, NUMERIC_INSERTS

STOCK_ICON = 0x03
STOCK_ICON_WIDTH = 16
# The pinned USA1.0 DMA21 contains cells through CONTROL_PAD (0xAA).
# D_PAD (0xAB) is a codec name but has no stock texture and is unused here.
STOCK_ICON_MAX = 0xAA
ITEM_QUEST_THRESHOLD = 0x66
ITEM_GAP = 4
FORMAT = "ootfa-message-stream-v6-font-metrics"
WIRE_FORMAT = "ootfa-message-stream-v4"
PROVENANCE = "cluster-v5-unchanged-v4-wire-and-bounds"
_JOINERS = {"\u200c", "\u200d"}
_UNSUPPORTED_CONTROLS = {"BACKGROUND", "OCARINA", "TWO_CHOICE", "THREE_CHOICE"}
_CHOICE_COUNTS = {"TWO_CHOICE": 2, "THREE_CHOICE": 3}
_CHOICE_CURSOR_SIZE = 12  # Original16px I4 arrow at English75%scale.
_CHOICE_RIGHT_RESERVE = 20  #12px cursor plus8px clear space.
_CONTROL_CODES = {name: (code, width) for code, (name, width) in CONTROLS.items()}
_ICON_CODES = {name: code for code, name in ICONS.items()}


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
            try:
                logical_clusters(token["text"])
            except ValueError as error:
                raise StreamError(str(error)) from error
    return tokens

def _font_index(metadata: dict) -> dict[str, dict]:
    glyphs = metadata.get("glyphs")
    if not isinstance(glyphs, list) or not glyphs:
        raise StreamError("Font metadata must contain a nonempty glyph bank")
    by_char = {}
    indices = set()
    for glyph in glyphs:
        char = glyph.get("character")
        if not isinstance(char, str) or char in by_char:
            raise StreamError("Font bank characters must be unique Unicode characters")
        try:
            validate_glyph_key(char)
        except ValueError as error:
            raise StreamError(str(error)) from error
        index = _bounded(glyph.get("index"), 0, 65535, "font glyph index")
        if index in indices:
            raise StreamError("Font bank indices must be unique")
        advance = glyph.get("advance")
        if (isinstance(advance, bool) or not isinstance(advance, (int, float)) or
                not math.isfinite(advance) or advance < 0 or advance > 255):
            raise StreamError("Font glyph advance must be finite and nonnegative")
        _bounded(glyph.get("texture_shift_y", 0), -16, 16, "font vertical texture shift")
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



def _descriptor(record: dict) -> bytes:
    x = _bounded(record.get("x"), 0, MAX_X, "x")
    y = _bounded(record.get("y"), 0, MAX_Y, "y")
    kind = record.get("type")
    if kind == "glyph":
        index = _bounded(record.get("glyph_index"), 0, 65535, "glyph_index")
        return bytes((ESCAPE, GLYPH, index >> 8, index & 255, x, y))
    if kind == "stock_icon":
        _bounded(x, 0, 240 - STOCK_ICON_WIDTH, "stock icon x")
        code = _bounded(record.get("stock_code"), 0x9F, STOCK_ICON_MAX, "stock icon code")
        if code not in ICONS:
            raise StreamError("Unknown stock icon code")
        reserved = _bounded(record.get("reserved", 0), 0, 0, "stock icon reserved byte")
        return bytes((ESCAPE, STOCK_ICON, code, x, y, reserved))
    if kind != "anchor":
        raise StreamError("Unknown positioned record type")
    run = _bounded(record.get("run_id"), 0, MAX_ANCHORS - 1, "run_id")
    reserve = _bounded(record.get("reserved_width"), 1, 255, "reserved_width")
    return bytes((ESCAPE, ANCHOR, run, x, y, reserve))


def encode_stream(records: list[dict]) -> bytes:
    """Lossless typed codec; operand bytes remain atomic, even when equal to 03."""
    if not isinstance(records, list):
        raise StreamError("Stream records must be a list")
    output, ended, padded = bytearray(), False, False
    for record in records:
        if not isinstance(record, dict):
            raise StreamError("Stream records must be objects")
        kind = record.get("type")
        if ended:
            if kind != "padding" or padded:
                raise StreamError("Only one padding token is allowed after END")
            output.extend(encode_message([{"type": "control", "name": "END"}, record])[1:])
            padded = True
        elif kind in {"glyph", "anchor", "stock_icon"}:
            output.extend(_descriptor(record))
        elif kind == "raw":
            raise StreamError("Unknown raw bytes are not allowed in a typed stream")
        elif kind == "control" and record.get("name") == "END":
            output.extend(encode_message([record]))
            ended = True
        else:
            try:
                output.extend(encode_message([record, {"type": "control", "name": "END"}])[:-1])
            except ValueError as error:
                raise StreamError(str(error)) from error
    if not ended:
        raise StreamError("Stream has no END terminator")
    return bytes(output)


def decode_stream(data: bytes) -> list[dict]:
    if not isinstance(data, bytes):
        raise StreamError("Stream data must be bytes")
    records, stock, offset = [], bytearray(), 0

    def flush():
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
            elif subtype == STOCK_ICON:
                record = {"type": "stock_icon", "stock_code": a, "x": b, "y": x, "reserved": y}
            else:
                raise StreamError(f"Unknown descriptor subtype {subtype} at byte {offset}")
            _descriptor(record)
            records.append(record)
            offset += RECORD_BYTES
        elif code in CONTROLS:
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


@dataclass
class CompiledStream:
    data: bytes
    records: list[dict]
    report: dict

    def to_dict(self):
        return {"format": FORMAT, "data_hex": self.data.hex(),
                "records": deepcopy(self.records), "report": deepcopy(self.report)}


def _layout(items: list[dict], font: dict[str, dict]):
    logical = "".join(item["char"] for item in items)
    visible = [item for item in items if item["char"] not in _JOINERS]
    shaped = visual_glyphs(logical)
    if len(shaped) != len(visible) or sorted(i for _, i in shaped) != list(range(len(visible))):
        raise StreamError("Shaping did not preserve a dense one-glyph mapping; cluster support is required")
    positioned, advance, left, right = [], 0.0, 0, 0
    last_atomic_right = None
    for character, index in shaped:
        item = visible[index]
        if item["kind"] in {"insert", "icon"}:
            placed = round(advance)
            # An atom must clear earlier ink, including a positive overhang.
            if placed < right:
                advance += right - placed
                placed = right
            extent = item["reserved_width"] if item["kind"] == "insert" else item.get("occupied_width", STOCK_ICON_WIDTH)
            left, right = min(left, placed), max(right, placed + extent)
            last_atomic_right = placed + extent
        else:
            if character not in font:
                raise StreamError(f"Font bank lacks cluster {character!r}; regenerate it from joined logical lines")
            glyph = font[character]
            placed, extent = round(advance) - glyph["texture_shift_x"], glyph["advance"]
            box = glyph["ink_bbox"]
            if box is not None:
                if last_atomic_right is not None and placed + box[0] < last_atomic_right:
                    correction = last_atomic_right - (placed + box[0])
                    advance += correction
                    placed += correction
                left, right = min(left, placed + box[0]), max(right, placed + box[2])
        positioned.append((item, character, placed))
        advance += extent
    right = max(right, round(advance))
    return positioned, right - left, right


def _wrap(items, font, width, auto_wrap):
    if _layout(items, font)[1] <= width:
        return [items]
    if not auto_wrap:
        raise StreamError(f"Line is {_layout(items, font)[1]}px wide, exceeds {width}px; rephrase or enable word wrapping")
    # Same source-bound wrapping policy as v2; atomic placeholders never split.
    import re
    logical = "".join(item["char"][0] for item in items)
    words = [items[m.start():m.end()] for m in re.finditer(r"\S+\s*|\s+", logical)]
    lines, current = [], []
    for word in words:
        if _layout(word, font)[1] > width:
            raise StreamError(f"Atomic word/run is {_layout(word, font)[1]}px wide, exceeds {width}px; rephrase it")
        if current and _layout(current + word, font)[1] > width:
            lines.append(current)
            current = word
        else:
            current += word
    return lines + ([current] if current else []) or [[]]


def _validate_ink(records, font, width, left_limit=0, *, stock_height=16):
    """Check actual static ink and atomic intervals; glyph joining may overlap."""
    indexed = {glyph["index"]: glyph for glyph in font.values()}
    spans = []
    for record in records:
        kind = record.get("type")
        if kind not in {"glyph", "anchor", "stock_icon"}:
            continue
        x, y = record["x"], record["y"]
        if kind == "glyph":
            if record["glyph_index"] not in indexed:
                raise StreamError("Positioned glyph index is absent from font")
            box = indexed[record["glyph_index"]]["ink_bbox"]
            if box is None:
                continue
            left, right, top, bottom = x + box[0], x + box[2], y + box[1], y + box[3]
        else:
            extent = stock_height if kind == "stock_icon" else record.get("actual_width", record["reserved_width"])
            left, right, top, bottom = x, x + extent, y, y + stock_height
        if left < left_limit or right > width or top < 0 or bottom > MAX_Y + 16:
            raise StreamError("Actual ink or atomic rectangle exceeds layout bounds")
        if left < right:
            row = y + indexed[record["glyph_index"]].get("texture_shift_y", 0) if kind == "glyph" else y
            spans.append((left, right, top, bottom, kind, row))
    for index, a in enumerate(spans):
        for b in spans[index + 1:]:
            if a[4] == b[4] == "glyph" and a[5] == b[5]:
                continue  # Connected letterforms intentionally share pixels.
            if max(a[0], b[0]) < min(a[1], b[1]) and max(a[2], b[2]) < min(a[3], b[3]):
                raise StreamError("Actual glyph ink overlaps a NAME reserve or stock icon")


def _pack_compact_lines(records, font, line_metrics, *, icon_offset=0, max_height=60):
    """Pack measured colored-ink rows with one pixel for stock drop shadow.

    Coordinates remain explicit; NEWLINE/page/event tokens are never changed.
    Names and icons reserve the complete12px texture height of the compact
    renderer. Empty source rows retain a12px gap instead of disappearing.
    """
    indexed = {glyph['index']: glyph for glyph in font.values()}
    previous_bottom = None
    offsets = {}
    for line in line_metrics:
        original_y = line['y']
        boxes = []
        for record in records:
            if record.get('line_y', record.get('y')) != original_y:
                continue
            if record['type'] == 'glyph':
                box = indexed[record['glyph_index']]['ink_bbox']
                if box is not None:
                    delta = record['y'] - original_y
                    boxes.append((box[1] + delta, box[3] + delta))
            elif record['type'] == 'stock_icon':
                delta = record["y"] - original_y
                boxes.append((icon_offset + delta, icon_offset + delta + 12))
            elif record['type'] == 'anchor':
                delta = record["y"] - original_y
                boxes.append((delta, delta + 12))
        if line.get('choice_option'):
            # Center the12px arrow on the option's actual colored ink. The
            # old origin at0 wasted the font's top bearing on every option.
            # Its explicit table Y can differ from the glyph's logical row.
            ink_top = min((b[0] for b in boxes), default=0)
            ink_bottom = max((b[1] for b in boxes), default=12)
            cursor_offset = max(0, (ink_top + ink_bottom - _CHOICE_CURSOR_SIZE) // 2)
            line['choice_cursor_offset'] = cursor_offset
            boxes.append((cursor_offset, cursor_offset + _CHOICE_CURSOR_SIZE))
        top, bottom = (min(b[0] for b in boxes), max(b[1] for b in boxes)) if boxes else (0, 12)
        origin = 0 if previous_bottom is None else max(0, previous_bottom + 1 - top)
        if origin + bottom > max_height:
            raise StreamError(f'Compact colored ink exceeds{max_height}px inside the64px textbox')
        offsets[original_y] = origin
        line.update(y=origin, ink_top=origin + top, ink_bottom=origin + bottom,
                    vertical_policy='actual-ink-plus-one-pixel-shadow-gap')
        previous_bottom = origin + bottom
    for record in records:
        if record.get('type') in {'glyph', 'anchor', 'stock_icon'}:
            original_y = record.get('line_y', record['y'])
            record['y'] = offsets[original_y] + record['y'] - original_y + (icon_offset if record['type'] == 'stock_icon' else 0)


def compile_stream(source_tokens: list[dict], translation_tokens: list,
                   font_metadata: dict, *, width=240, line_height=16,
                   max_lines=3, auto_wrap=False, message_id=None,
                   raw_limit=RAW_LIMIT, compact_layout=False,
                   allow_choices=False, compact_icon_offset=0,
                   compact_height=60, stock_metrics=None, allow_ocarina=False,
                   soft_newlines=()) -> CompiledStream:
    if (not isinstance(soft_newlines, (tuple, list)) or
            any(type(i) is not int or not 0 <= i < len(source_tokens) for i in soft_newlines) or
            len(set(soft_newlines)) != len(soft_newlines) or
            any(source_tokens[i] != {'type': 'control', 'name': 'NEWLINE'} for i in soft_newlines)):
        raise StreamError('Soft newline indices must identify unique original NEWLINE controls')
    if soft_newlines and (allow_ocarina or any(t.get('name') in _CHOICE_COUNTS for t in source_tokens)):
        raise StreamError('Visual newline reflow is not allowed for choices or OCARINA')
    _bounded(width, 16, 240, "width")
    if not isinstance(compact_layout, bool):
        raise StreamError('compact_layout must be boolean')
    if not isinstance(allow_choices, bool):
        raise StreamError('allow_choices must be boolean')
    _bounded(compact_icon_offset, 0, 2, 'compact_icon_offset')
    if compact_icon_offset and not compact_layout:
        raise StreamError('compact_icon_offset requires the compact profile')
    _bounded(compact_height, 60, 63, 'compact_height')
    if compact_height != 60 and not compact_layout:
        raise StreamError('compact_height requires the compact profile')
    _bounded(raw_limit, RAW_LIMIT, 8192, 'raw_limit')
    _bounded(line_height, 14 if compact_layout else 16, 40, "line_height")
    _bounded(max_lines, 1, 6, "max_lines")
    if compact_layout and (font_metadata.get('pixel_size') not in (11, 12, 13, 14) or line_height != 14 or max_lines > 4):
        raise StreamError('Compact profile requires11..14px bounded native I4,14px spacing and at most4lines')
    if (max_lines - 1) * line_height > MAX_Y:
        raise StreamError("Last line exceeds the descriptor's bounded Y range")
    if not isinstance(auto_wrap, bool):
        raise StreamError("auto_wrap must be boolean")
    tokens, font = _translated(source_tokens, translation_tokens), _font_index(font_metadata)
    report = {"format": FORMAT, "wire_format": WIRE_FORMAT, "provenance": PROVENANCE, "message_id": message_id,
              "status": "compiling", "game_validated": False, "native_runtime_validated": False,
              "width": width, "line_height": line_height,
              "limits": {"raw_bytes": raw_limit, "decoded_bytes_per_page": DECODED_LIMIT,
                         "stock_textures_per_page": FONT_CACHE_LIMIT, "anchors_per_page": MAX_ANCHORS},
              "pages": [], "unsupported": [], "compact_layout": compact_layout,
              "compact_icon_offset": compact_icon_offset,
              "compact_height": compact_height,
              "shift_policy": "preserve-source-bytes-ignore-legacy-indent-for-positioned-rtl",
              "source_shifts": [t["args_hex"] for t in tokens if t.get("name") == "SHIFT"],
              "item_icon_policy": "preserve-stock-leading-art-reserve-original-left-region",
              "ink_policy": "actual-custom-ink-with-atomic-clearance-stock-NAME-runtime-pending-E09"}
    if allow_ocarina and (not compact_layout or message_id not in {f'0x{i:04X}' for i in range(0x086D, 0x087D)}):
        raise StreamError('OCARINA requires the source-audited compact header allowlist')
    refused_controls = (_UNSUPPORTED_CONTROLS - (set(_CHOICE_COUNTS) if allow_choices else set()) -
                        ({'OCARINA'} if allow_ocarina else set()))
    unsupported = sorted({t.get("name", t["type"]) for t in tokens if t["type"] == "raw" or
                          (t["type"] == "control" and t["name"] in refused_controls) or
                          (t["type"] == "insert" and t["name"] != "NAME" and
                           (stock_metrics is None or t["name"] not in NUMERIC_INSERTS))})
    if unsupported:
        report.update(status="unsupported", unsupported=unsupported,
                      reason="Runtime/layout support required: " + ", ".join(unsupported))
        raise StreamError(report["reason"], report)

    def new_page():
        return {"lines": [[]], "events": [], "item_icons": [], "source_cursor_changed": False,
                "choice": None}

    pages, sequence, padding = [new_page()], 0, None
    for token_index, token in enumerate(tokens):
        page, kind = pages[-1], token["type"]
        if kind == "text":
            # Source text, even if translated empty, already moved the stock cursor.
            page["source_cursor_changed"] |= bool(source_tokens[token_index]["text"] or token["text"])
            for char, _ in logical_clusters(token["text"]):
                page["lines"][-1].append({"kind": "glyph", "char": char, "sequence": sequence,
                                           "source_token": token_index})
                sequence += 1
        elif kind in {"insert", "icon"}:
            page["source_cursor_changed"] = True
            item = {"kind": kind, "char": "A" if kind == "insert" else "\ufffc", "sequence": sequence,
                    "token": token, "source_token": token_index}
            if kind == "insert":
                item["reserved_width"] = (NAME_RESERVED_WIDTH if token["name"] == "NAME" else
                    occupied_reserve(insertion_spec(token), stock_metrics, 75 if compact_layout else 100))
            else:
                # Native compact stock sprites are rendered at75% (12px).
                # Keep the wire's conservative right-edge guard, but do not
                # waste four pixels between every pair of controller icons.
                item["occupied_width"] = 13 if compact_layout else 16
            page["lines"][-1].append(item)
            sequence += 1
        elif kind == "padding":
            padding = token
        else:
            if token['name'] in _CHOICE_COUNTS:
                if not compact_layout:
                    raise StreamError('Choice pages require the measured compact profile')
                if page['choice'] is not None:
                    raise StreamError('A source page may contain only one choice marker')
                if page['lines'][-1]:
                    raise StreamError('Choice marker must precede the first option on its source row')
                page['choice'] = {'count': _CHOICE_COUNTS[token['name']],
                                  'source_row_first': len(page['lines']) - 1}
            if token["name"] == "ITEM_ICON":
                if page["source_cursor_changed"] or page["item_icons"]:
                    report.update(status="unsupported", unsupported=["ITEM_ICON_LAYOUT"],
                                  reason="ITEM_ICON requires one leading icon per source page before text, SHIFT or NEWLINE")
                    raise StreamError(report["reason"], report)
                item_id = int(token["args_hex"], 16)
                dimension = 32 if item_id < ITEM_QUEST_THRESHOLD else 24
                left, top = (16, 8) if dimension == 32 else (18, 12)
                page["item_icons"].append({"source_token": token_index, "item_id": item_id,
                                           "x": left, "y": top, "width": dimension, "height": dimension,
                                           "reserved_left": left + dimension + ITEM_GAP})
            page["events"].append((sequence, deepcopy(token)))
            sequence += 1
            if token["name"] == "NEWLINE":
                page["source_cursor_changed"] = True
                if token_index not in soft_newlines:
                    page["lines"].append([])
            elif token["name"] == "SHIFT":
                page["source_cursor_changed"] = True
            elif token["name"] in {"BOX_BREAK", "BOX_BREAK_DELAYED"}:
                pages.append(new_page())

    records = []
    try:
        for page_index, page in enumerate(pages):
            lines, extra_newlines = [], []
            line_right_limits, source_rows = [], []
            choice = page['choice']
            if choice is not None:
                first = choice['source_row_first']
                if len(page['lines']) - first != choice['count']:
                    raise StreamError('Choice marker must have exactly its terminal option row count')
                for option in page['lines'][first:]:
                    if not any(item['kind'] != 'glyph' or
                               (item['char'] not in _JOINERS and not item['char'].isspace()) for item in option):
                        raise StreamError('Choice option source rows must be nonempty after translation')
            reserved_left = max((i["reserved_left"] for i in page["item_icons"]), default=0)
            available_width = width - reserved_left
            if available_width < 16:
                raise StreamError(f"Page {page_index + 1} leaves less than 16px beside original ITEM_ICON art")
            for source_row, hard_line in enumerate(page["lines"]):
                is_option = choice is not None and source_row >= choice['source_row_first']
                right_limit = width - (_CHOICE_RIGHT_RESERVE if is_option else 0)
                row_width = right_limit - reserved_left
                if row_width < 16:
                    raise StreamError('Choice cursor and ITEM_ICON leave less than16px for an option')
                wrapped = _wrap(hard_line, font, row_width, False if is_option else auto_wrap)
                if choice is not None and len(wrapped) != 1:
                    raise StreamError('Choice pages must preserve their source line breaks; rephrase the header')
                for continuation in wrapped[1:]:
                    extra_newlines.append((continuation[0]["sequence"] - 0.5,
                                           {"type": "control", "name": "NEWLINE", "generated_wrap": True}))
                lines.extend(wrapped)
                line_right_limits.extend([right_limit] * len(wrapped))
                source_rows.extend([source_row] * len(wrapped))
            if len(lines) > max_lines:
                raise StreamError(f"Page {page_index + 1} needs {len(lines)} lines, permits {max_lines}; rephrase without moving its page/event controls")
            events = list(page["events"]) + extra_newlines
            logical_indices = {item["sequence"]: rank for rank, item in enumerate(
                item for line in lines for item in line if item["char"] not in _JOINERS)}
            anchor_count, stock_slots, line_metrics = 0, 0, []
            for row, line in enumerate(lines):
                positioned, occupied, ink_right = _layout(line, font)
                right_limit = line_right_limits[row]
                edge_shift = max([0] + [placed + right_limit - ink_right - (240 - STOCK_ICON_WIDTH)
                                       for item, _, placed in positioned if item["kind"] == "icon"])
                line_metrics.append({"line": row, "y": row * line_height, "occupied_width": occupied,
                                     "logical_atoms": len(positioned), "left_limit": reserved_left,
                                     "right_limit": right_limit - edge_shift})
                if choice is not None and source_rows[row] >= choice['source_row_first']:
                    line_metrics[-1]['choice_option'] = True
                vertical_shift = max(0, max((font[char].get("texture_shift_y", 0)
                                      for item, char, _ in positioned if item["kind"] == "glyph"), default=0))
                for item, char, placed in positioned:
                    bearing_y = font[char].get("texture_shift_y", 0) if item["kind"] == "glyph" else 0
                    common = {"x": placed + right_limit - ink_right - edge_shift,
                              "y": row * line_height + vertical_shift - bearing_y,
                              "line_y": row * line_height, "page": page_index,
                              "logical_index": logical_indices[item["sequence"]], "source_token": item["source_token"]}
                    if item["kind"] == "insert":
                        if anchor_count >= MAX_ANCHORS:
                            raise StreamError(f"Page {page_index + 1} exceeds {MAX_ANCHORS} dynamic anchors")
                        record = {"type": "anchor", "run_id": anchor_count, "reserved_width": item["reserved_width"],
                                  "name": item["token"]["name"], **common}
                        anchor_count, stock_slots = anchor_count + 1, stock_slots + (8 if item["token"]["name"] == "NAME" else insertion_spec(item["token"]).slots)
                        events.extend(((item["sequence"], record), (item["sequence"] + 0.25, deepcopy(item["token"]))))
                    elif item["kind"] == "icon":
                        record = {"type": "stock_icon", "stock_code": _ICON_CODES[item["token"]["name"]],
                                  "reserved": 0, "name": item["token"]["name"], **common}
                        stock_slots += 1
                        events.append((item["sequence"], record))
                    else:
                        record = {"type": "glyph", "glyph_index": font[char]["index"], **common}
                        events.append((item["sequence"], record))
                    _descriptor(record)
            ordered = [event for _, event in sorted(events, key=lambda event: event[0])]
            if compact_layout:
                _pack_compact_lines(ordered, font, line_metrics, icon_offset=compact_icon_offset,
                                    max_height=compact_height)
            _validate_ink(ordered, font, width, reserved_left, stock_height=12 if compact_layout else 16)
            if allow_ocarina:
                if len(pages) != 1 or any(line for line in page['lines'][1:]):
                    raise StreamError('OCARINA may draw only one visible source header row')
                indexed_glyphs = {glyph['index']: glyph for glyph in font.values()}
                for record in ordered:
                    if record['type'] == 'glyph':
                        box = indexed_glyphs[record['glyph_index']]['ink_bbox']
                        bottom = record['y'] + (box[3] if box else 0)
                    elif record['type'] == 'stock_icon':
                        bottom = record['y'] + 12
                    elif record['type'] == 'anchor':
                        raise StreamError('No dynamic insert is audited in an OCARINA header')
                    else:
                        continue
                    if bottom > 16:
                        raise StreamError('OCARINA header ink would overlap the original staff')
            decoded_bytes = sum(1 if e["type"] in {"glyph", "stock_icon"} else
                                0 if e["type"] == "anchor" else
                                (8 if e["name"] == "NAME" else insertion_spec(e).slots) if e["type"] == "insert" else
                                1 + _CONTROL_CODES[e["name"]][1] for e in ordered)
            if decoded_bytes > DECODED_LIMIT:
                raise StreamError(f"Page {page_index + 1} needs at most {decoded_bytes} decoded bytes, exceeds {DECODED_LIMIT}")
            if stock_slots > FONT_CACHE_LIMIT:
                raise StreamError(f"Page {page_index + 1} needs {stock_slots} stock textures, exceeds {FONT_CACHE_LIMIT}")
            report["pages"].append({"page": page_index, "lines": line_metrics,
                                     "glyphs": sum(e["type"] == "glyph" for e in ordered),
                                     "stock_icons": sum(e["type"] == "stock_icon" for e in ordered),
                                     "item_icons": deepcopy(page["item_icons"]), "reserved_left": reserved_left,
                                     "anchors": anchor_count, "decoded_bytes_upper_bound": decoded_bytes,
                                     "stock_texture_slots_upper_bound": stock_slots, "generated_newlines": len(extra_newlines)})
            if choice is not None:
                option_rows = [line for line in line_metrics if line.get('choice_option')]
                cursor_y = [line['y'] + line.get('choice_cursor_offset', 0) for line in option_rows]
                if (len(cursor_y) != choice['count'] or
                        any(y < 0 or y + _CHOICE_CURSOR_SIZE > compact_height for y in cursor_y) or
                        any(b <= a for a, b in zip(cursor_y, cursor_y[1:]))):
                    raise StreamError('Choice cursor rectangles exceed the measured compact page')
                report['pages'][-1]['choice'] = {
                    'count': choice['count'], 'cursor_x': width - _CHOICE_CURSOR_SIZE,
                    'cursor_y': cursor_y, 'source_row_first': choice['source_row_first']}
            records.extend(ordered)
        if padding is not None:
            records.append(deepcopy(padding))
        data = encode_stream(records)
        report["raw_bytes"] = len(data)
        if len(data) > raw_limit:
            raise StreamError(f"Message requires {len(data)} raw bytes, exceeds profile {raw_limit}; split/rephrase or implement page-wise ROM loads")
        report["status"] = "compiled-not-game-validated"
        report['visual_soft_newlines'] = list(soft_newlines)
        return CompiledStream(data, records, report)
    except (StreamError, ValueError) as error:
        report.update(status="does-not-fit", reason=str(error))
        raise StreamError(str(error), report) from error


def resolve_anchor_positions(records, actual_widths, *, font_metadata=None, width=240, left_limit=0,
                             compact_icon_offset=0):
    """Reference shrink for glyphs/icons; measured widths must include stock ink.

    This does not measure actual saved-name textures. Passing advance sums for
    stock f/T remains unsafe; native stock NAME measurement is the separate E09
    gate. Supplying font_metadata additionally validates resolved custom ink.
    """
    # For decoded wire records with composite cells, font metadata is required:
    # the native v7 row is encoded_y + the signed per-cell vertical bearing.
    anchors = [r for r in records if r.get("type") == "anchor"]
    if len(anchors) > MAX_ANCHORS or len({a["run_id"] for a in anchors}) != len(anchors):
        raise StreamError("Anchor ids must be unique within one bounded page")
    if set(actual_widths) != {a["run_id"] for a in anchors}:
        raise StreamError("Provide exactly one measured width for every page anchor")
    _bounded(compact_icon_offset, 0, 2, "compact_icon_offset")
    indexed = ({entry["index"]: entry for entry in _font_index(font_metadata).values()}
               if font_metadata is not None else None)

    def recovered_row(record):
        if record.get("type") == "stock_icon" and indexed is not None:
            return record["y"] - compact_icon_offset
        if record.get("type") == "glyph" and indexed is not None:
            if record["glyph_index"] not in indexed:
                raise StreamError("Positioned glyph index is absent from font")
            return record["y"] + indexed[record["glyph_index"]].get("texture_shift_y", 0)
        return record.get("line_y", record["y"]) if indexed is None else record["y"]

    deltas = {}
    for anchor in anchors:
        _descriptor(anchor)
        actual = _bounded(actual_widths[anchor["run_id"]], 0, anchor["reserved_width"], "actual occupied dynamic width")
        deltas[anchor["run_id"]] = anchor["reserved_width"] - actual
    result = deepcopy(records)
    for original, adjusted in zip(records, result):
        if original.get("type") not in {"glyph", "anchor", "stock_icon"}:
            continue
        shift = sum(deltas[a["run_id"]] for a in anchors if recovered_row(a) == recovered_row(original) and a["x"] > original["x"])
        if original["type"] == "anchor":
            shift += deltas[original["run_id"]]
            adjusted["actual_width"] = actual_widths[original["run_id"]]
        adjusted["x"] = original["x"] + shift
        _descriptor(adjusted)
    if font_metadata is not None:
        _validate_ink(result, _font_index(font_metadata), width, left_limit,
                      stock_height=12 if compact_icon_offset else 16)
    return result


def corpus_fit_report(catalog: dict, font_metadata: dict, **options):
    escape = verify_escape_unused(catalog)
    results = []
    for entry in catalog["entries"]:
        if entry.get("translation_tokens") is None or entry.get("internal"):
            results.append({"message_id": entry["id"], "status": "skipped-internal-or-untranslated"})
            continue
        try:
            result = compile_stream(entry["source_tokens"], entry["translation_tokens"], font_metadata,
                                    message_id=entry["id"], **options)
            results.append(result.report)
        except StreamError as error:
            report = deepcopy(error.report)
            report.setdefault("message_id", entry["id"])
            report.setdefault("game_validated", False)
            results.append(report)
    compiled = sum(r["status"] == "compiled-not-game-validated" for r in results)
    return {"format": "ootfa-stream-fit-report-v5", "provenance": PROVENANCE, "escape_verification": escape,
            "messages": len(results), "compiled": compiled, "refused_or_skipped": len(results) - compiled,
            "results": results, "game_validated": False, "native_runtime_validated": False,
            "font_glyph_count": font_metadata["glyph_count"], "atlas_bytes": font_metadata["glyph_count"] * 128}
