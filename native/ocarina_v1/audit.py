#!/usr/bin/env python3
"""Read-only OCARINA source/control/header audit; never relaxes a compiler guard.

The sole output is a fresh private audit JSON. This is measurement and an input
contract for a later guarded implementation, not a generated stream or ROM.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

from ootfa.messages import CONTROLS, encode_message
from ootfa.stream import _font_index, _translated
from ootfa.stream_v3 import _layout
from ootfa.text import normalize_persian

ROOT = Path(__file__).resolve().parents[2]
TREE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"
REVISION = "14759abf9abb4295de142cdc1452998630ea70fb"
ALLOWED = {"QUICKTEXT_ENABLE", "QUICKTEXT_DISABLE", "SHIFT", "COLOR", "NEWLINE", "OCARINA", "END"}
SOURCE_PATHS = ("src/code/z_message.c", "src/code/z_construct.c", "src/code/z_kanfont.c",
                "include/message.h", "include/message_data_fmt.h", "include/ocarina.h", "include/font.h",
                "src/overlays/actors/ovl_En_Fu/z_en_fu.c",
                "src/overlays/actors/ovl_En_Skj/z_en_skj.c",
                "src/overlays/actors/ovl_En_Kakasi/z_en_kakasi.c",
                "src/overlays/actors/ovl_En_Kakasi3/z_en_kakasi3.c",
                "src/overlays/actors/ovl_En_Fr/z_en_fr.c")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def function_body(source: str, name: str) -> str:
    match = re.search(r"\b(?:void|u8|u16)\s+" + re.escape(name) + r"\([^;]*?\)\s*\{", source)
    if not match:
        raise ValueError("Function missing: " + name)
    # Ignore strings and comments when matching C braces.
    tokens = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*.*?\*/|//[^\n]*|[{}]', re.S)
    depth = 1
    for token in tokens.finditer(source, match.end()):
        if token.group() == "{":
            depth += 1
        elif token.group() == "}":
            depth -= 1
            if depth == 0:
                return source[match.start():token.end()]
    raise ValueError("Unclosed function: " + name)


def audit(output: Path, tree: Path = TREE) -> dict:
    if output.exists() or output.is_symlink() or not output.resolve().is_relative_to((ROOT / "private").resolve()):
        raise ValueError("Choose a fresh private JSON output")
    pins = {}
    for name in SOURCE_PATHS:
        actual = (tree / name).read_bytes()
        pinned = subprocess.check_output(["git", "-C", str(tree), "show", f"{REVISION}:{name}"])
        if actual != pinned:
            raise ValueError("Pinned source mismatch: " + name)
        pins[name] = sha(actual)
    source = (tree / "src/code/z_message.c").read_text()
    functions = {name: sha(function_body(source, name).encode()) for name in (
        "Message_HandleOcarina", "Message_DrawText", "Message_Decode", "Message_StartOcarinaImpl",
        "Message_DrawTextBox", "Message_DrawMain", "Message_GetState")}
    catalog_path = ROOT / "private/messages-catalog.json"
    all_entries = json.loads(catalog_path.read_text())["entries"]
    entries = [e for e in all_entries if any(t.get("name") == "OCARINA" for t in e["source_tokens"])]
    if [e["id"] for e in entries] != [f"0x{x:04X}" for x in range(0x86D, 0x87D)]:
        raise ValueError("OCARINA source ID set differs from audited16")
    draft_path = ROOT / "translations/fa/rest-02.json"
    drafts = {e["id"]: e for e in json.loads(draft_path.read_text())["entries"]}
    font_path = ROOT / "private/ootfa-v5-fit-20261101-a2-generated/font-compact/font.json"
    font = _font_index(json.loads(font_path.read_text()))
    controls = {name: width for name, width in CONTROLS.values()}
    rows = []
    for entry in entries:
        tokens, label = entry["source_tokens"], entry["id"]
        if sha(encode_message(tokens)) != entry["source_sha256"] or entry["source_sha256"] != drafts[label]["source_sha256"]:
            raise ValueError("Source/draft message hash mismatch: " + label)
        unpadded = [t for t in tokens if t["type"] != "padding"]
        names = [t["name"] for t in tokens if t["type"] == "control"]
        if entry["box_type"] != 3 or entry["box_position"] != 0 or set(names) - ALLOWED:
            raise ValueError("OCARINA message box/control shape changed: " + label)
        if [t.get("name") for t in unpadded[-2:]] != ["OCARINA", "END"] or names.count("OCARINA") != 1:
            raise ValueError("Expected exactly one terminal OCARINA immediately before END")
        translated = _translated(tokens, drafts[label]["texts"])
        items, after_newline, icons = [], False, []
        for index, token in enumerate(translated):
            if token.get("name") == "NEWLINE":
                after_newline = True
            elif token["type"] == "text":
                if after_newline and token["text"]:
                    raise ValueError("Visible translated text follows first source row")
                for char in normalize_persian(token["text"]):
                    items.append({"kind": "glyph", "char": char, "sequence": len(items), "source_token": index})
            elif token["type"] == "icon":
                if after_newline:
                    raise ValueError("Button icon follows first source row")
                icons.append(token["name"])
                items.append({"kind": "icon", "char": "\ufffc", "sequence": len(items),
                              "source_token": index, "token": token})
            elif token["type"] not in {"control", "padding"}:
                raise ValueError("Unexpected OCARINA source token family")
        positioned, width, right = _layout(items, font)
        ink_boxes = []
        for item, char, placed in positioned:
            x = placed + 240 - right
            if item["kind"] == "icon":
                ink_boxes.append([x, 2, x + 12, 14])
            elif font[char]["ink_bbox"] is not None:
                box = font[char]["ink_bbox"]
                ink_boxes.append([x + box[0], box[1], x + box[2], box[3]])
        decoded = len(positioned) + sum(1 + controls[t["name"]] for t in tokens if t["type"] == "control")
        raw = len(positioned) * 6 + sum(1 + controls[t["name"]] for t in tokens if t["type"] == "control")
        maximum_bottom = max((b[3] for b in ink_boxes), default=0)
        fits = width <= 240 and maximum_bottom <= 16 and decoded < 200 and len(icons) <= 120
        if any(b[0] < 0 or b[2] > 240 for b in ink_boxes):
            fits = False
        action = int(label, 16) - 0x86E if int(label, 16) >= 0x870 else None
        rows.append({"id": label, "source_sha256": entry["source_sha256"],
                     "source_control_counts": dict(Counter(names)), "source_tokens": tokens,
                     "draft_texts": drafts[label]["texts"], "icons": icons,
                     "teaching_action_if_applicable": f"0x{action:02X}" if action is not None else None,
                     "visible_header": bool(items), "source_rows_including_trailing_empty": names.count("NEWLINE") + 1,
                     "measurement_only_not_a_compiled_stream": True, "width_with_conservative16px_icon_reserves": width,
                     "header_maximum_colored_ink_bottom": maximum_bottom,
                     "proposed_shadow_bottom": maximum_bottom + 1 if ink_boxes else 0,
                     "estimated_decoded_slots_including_end": decoded, "estimated_raw_bytes_including_end": raw,
                     "stock_cache_slots": len(icons), "proposed_header_bounds_pass": fits})
    result = {"format": "ootfa-ocarina-v1-source-audit", "source_revision": REVISION,
              "source_pins": pins, "function_body_sha256": functions,
              "catalog_sha256": sha(catalog_path.read_bytes()), "draft_sha256": sha(draft_path.read_bytes()),
              "measurement_font_path": str(font_path.relative_to(ROOT)), "measurement_font_sha256": sha(font_path.read_bytes()),
              "entries": rows, "summary": {"source_messages": len(rows),
                  "visible_headers": sum(r["visible_header"] for r in rows),
                  "proposed_header_bounds_pass": sum(r["proposed_header_bounds_pass"] for r in rows),
                  "max_header_width": max(r["width_with_conservative16px_icon_reserves"] for r in rows),
                  "max_decoded_slots": max(r["estimated_decoded_slots_including_end"] for r in rows),
                  "max_raw_bytes": max(r["estimated_raw_bytes_including_end"] for r in rows)},
              "implementation_modified": False, "compiler_refusal_removed": False,
              "state_machine_execution": "unrun", "emulator_validation": "unrun"}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.output)["summary"], sort_keys=True))
