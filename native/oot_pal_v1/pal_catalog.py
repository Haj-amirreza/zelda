"""Original, read-only PAL1.1 catalog/profile extraction and strict draft binding.

This module never patches ROMs or source. PAL addresses come from the matched
regional linker map and config; US DMA indices/table offsets are not used for
PAL. Retail messages, raw table bytes, pixels and bound drafts stay private.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import subprocess

from ootfa.messages import encode_message, export_catalog
from ootfa.rom import (extract_dma_file, extract_english_messages, parse_message_table,
                       read_dma_table)
from ootfa.translation import validate_translation_segments

ROOT = Path(__file__).resolve().parents[2]
REVISION = "14759abf9abb4295de142cdc1452998630ea70fb"
PAL_ROM_SHA256 = "74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c"
US_ROM_SHA256 = "c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506"
TREE = ROOT / "private/builds/oot-pal11-reference-20261102"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def symbol(linker: str, name: str) -> int:
    matches = re.findall(r"^\s*0x([0-9A-Fa-f]+)\s+" + re.escape(name) + r"(?:\s+=.*?)?\s*$", linker, re.M)
    if len(matches) != 1:
        raise ValueError("Expected exactly one regional linker symbol: " + name)
    return int(matches[0], 16)


def segment(rom: bytes, entries, linker: str, name: str):
    start = symbol(linker, "_" + name + "SegmentRomStart")
    end = symbol(linker, "_" + name + "SegmentRomEnd")
    matches = [(i, e) for i, e in enumerate(entries) if (e.vrom_start, e.vrom_end) == (start, end)]
    if len(matches) != 1:
        raise ValueError("Regional linker segment does not match exactly one DMA range: " + name)
    index, entry = matches[0]
    data = extract_dma_file(rom, entry)
    return data, {"name": name, "dma_index": index, "vrom_start": start, "vrom_end": end,
                  "rom_start": entry.rom_start, "rom_end": entry.rom_end,
                  "bytes": len(data), "sha256": digest(data)}


def table_bytes(code: bytes, offset: int):
    """Keep every row byte, including the reserved byte and FFFF sentinel."""
    for index in range(8193):
        position = offset + index * 8
        if position < 0 or position + 8 > len(code):
            raise ValueError("Regional English message table is truncated")
        if struct.unpack_from(">H", code, position)[0] == 0xFFFF:
            return code[offset:position + 8]
    raise ValueError("Regional English message table has no bounded sentinel")


def control_skeleton(tokens):
    return [deepcopy(t) for t in tokens if t["type"] not in {"text", "padding"}]


def slot_skeleton(tokens):
    return [{"type": "text-slot"} if t["type"] == "text" else deepcopy(t)
            for t in tokens if t["type"] != "padding"]


def bind_draft(pal: dict | None, us: dict, draft: dict):
    """Bind only strict source-compatible drafts; never edit a control/operand."""
    if draft["id"] != us["id"] or draft["source_sha256"] != us["source_sha256"]:
        raise ValueError("Draft provenance does not identify the exact US source")
    reasons = []
    if pal is None:
        return None, ["id-absent-from-PAL"]
    if pal["id"] != draft["id"]:
        raise ValueError("Refusing a cross-ID binding")
    for source in (us, pal):
        if digest(encode_message(source["source_tokens"])) != source["source_sha256"]:
            raise ValueError("Source token bytes do not match their binding provenance")
    if pal.get("internal"):
        return None, ["internal-message"]
    if control_skeleton(pal["source_tokens"]) != control_skeleton(us["source_tokens"]):
        reasons.append("nontext-control-skeleton-differs")
    count = sum(t["type"] == "text" for t in pal["source_tokens"])
    if count != len(draft["texts"]):
        reasons.append("text-fragment-count-differs")
    if not reasons and slot_skeleton(pal["source_tokens"]) != slot_skeleton(us["source_tokens"]):
        reasons.append("text-slot-placement-differs")
    if reasons:
        return None, reasons
    bound = deepcopy(draft)
    bound["source_sha256"] = pal["source_sha256"]
    bound["status"] = "draft"
    bound["regional_binding"] = {"policy": "same-id-exact-control-and-slot-skeleton-v1",
        "original_US_source_sha256": us["source_sha256"], "PAL_source_sha256": pal["source_sha256"],
        "literary_review": "pending", "in_game_review": "unrun"}
    old_texts = [t["text"] for t in us["source_tokens"] if t["type"] == "text"]
    new_texts = [t["text"] for t in pal["source_tokens"] if t["type"] == "text"]
    bound["regional_binding"]["source_text_changed"] = old_texts != new_texts
    bound["regional_binding"]["source_review"] = "required" if old_texts != new_texts else "same-English-text"
    return bound, []


def metrics(font: bytes, code: bytes, widths_offset: int):
    if len(font) % 128 or widths_offset < 0 or widths_offset + 144 * 4 > len(code):
        raise ValueError("Regional font/width table geometry is invalid")
    widths = struct.unpack_from(">144f", code, widths_offset)
    if any(not math.isfinite(w) or not 0 <= w <= 32 for w in widths):
        raise ValueError("Regional stock width table contains invalid values")
    cells = []
    for value in range(32, 127):
        data = font[(value - 32) * 128:(value - 31) * 128]
        occupied = [i * 2 + half for i, byte in enumerate(data)
                    for half, intensity in enumerate((byte >> 4, byte & 15)) if intensity]
        bbox = ([min(p % 16 for p in occupied), min(p // 16 for p in occupied),
                 max(p % 16 for p in occupied) + 1, max(p // 16 for p in occupied) + 1]
                if occupied else [0, 0, 0, 0])
        cells.append({"character": chr(value), "raw_sFontWidths": widths[value - 32],
                      "floor_width": int(widths[value - 32]), "ink_bbox": bbox,
                      "cell_sha256": digest(data)})
    return {"format": "ootfa-pal11-stock-font-metrics-v1", "texture": "16x16 I4",
            "widths": list(widths), "ascii": cells,
            "advance_warning": "Future runtime must explicitly choose/verify stock float-times-scale versus cast-before-scale behavior; metrics alone do not validate a draw hook"}


def extract(tree: Path, rom: bytes):
    if digest(rom) != PAL_ROM_SHA256 or rom[0x3B:0x40] != b"NZLP\x01":
        raise ValueError("Expected the pinned private pristine PAL1.1 EU ROM")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tree, text=True).strip() != REVISION:
        raise ValueError("PAL source revision differs from pin")
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=tree, text=True).strip():
        raise ValueError("PAL pristine source has tracked edits")
    baseline = tree / "build/pal-1.1/oot-pal-1.1-compressed.z64"
    if baseline.read_bytes() != rom:
        raise ValueError("Matched PAL baseline no longer equals the original")
    config_path = tree / "baseroms/pal-1.1/config.yml"
    config = config_path.read_text()
    offset = int(re.search(r"^dmadata_start:\s*(0x[0-9A-Fa-f]+)\s*$", config, re.M)[1], 16)
    if offset != 0x7950 or not re.search(r"^text_lang:\s*PAL\s*$", config, re.M):
        raise ValueError("Unexpected regional DMA/text configuration")
    map_path = tree / "build/pal-1.1/oot-pal-1.1.map"
    linker = map_path.read_text()
    entries = read_dma_table(rom, offset)
    banks, records = {}, {}
    for name in ("code", "nes_message_data_static", "ger_message_data_static", "fra_message_data_static", "nes_font_static"):
        banks[name], records[name] = segment(rom, entries, linker, name)
    code_start = symbol(linker, "_codeSegmentStart")
    table_vram = symbol(linker, "sNesMessageEntryTable")
    table_offset = table_vram - code_start
    raw_table = table_bytes(banks["code"], table_offset)
    raw_records = parse_message_table(banks["code"], banks["nes_message_data_static"], table_offset)
    catalog = export_catalog(raw_records)
    if len(raw_table) != (len(catalog["entries"]) + 1) * 8:
        raise ValueError("Message catalog count disagrees with raw table geometry")
    # An independent concatenation reconstructs the complete message bank,
    # including END and every padding byte, without trusting metadata hashes.
    reconstructed = b"".join(encode_message(e["source_tokens"]) for e in catalog["entries"])
    if reconstructed != banks["nes_message_data_static"]:
        raise ValueError("PAL English catalog does not reconstruct its entire bank")
    first = symbol(linker, "sGerMessageEntryTable") - code_start
    second = symbol(linker, "sFraMessageEntryTable") - code_start
    last = symbol(linker, "sStaffMessageEntryTable") - code_start
    pointer_tables = {"GER": banks["code"][first:second], "FRA": banks["code"][second:last]}
    profile = {"format": "ootfa-regional-profile-v1", "id": "pal-1.1-eu-eng-v1",
        "source_revision": REVISION, "VERSION": "pal-1.1", "REGION": "EU", "platform": "N64",
        "tv_hz": 50, "language": {"ENG": 0, "GER": 1, "FRA": 2}, "target_language_slot": "ENG",
        "rom_sha256": PAL_ROM_SHA256, "dma_table_offset": offset, "dma_entries": len(entries),
        "code_vram": code_start, "english_table_vram": table_vram, "english_table_code_offset": table_offset,
        "english_table": {"entry_bytes": 8, "entries": len(catalog["entries"]),
                          "internal_ids_preserved": [e["id"] for e in catalog["entries"] if e["internal"]],
                          "bytes_including_sentinel": len(raw_table), "sha256": digest(raw_table)},
        "other_language_pointer_tables": {name: {"entry_bytes": 4, "bytes": len(data),
                                                  "sha256": digest(data), "policy": "preserve-original"}
                                          for name, data in pointer_tables.items()},
        "segments": records, "stock_font": {"cell": [16, 16], "format": "I4", "cell_bytes": 128,
            "cells": len(banks["nes_font_static"]) // 128, "bytes": len(banks["nes_font_static"]),
            "sha256": digest(banks["nes_font_static"]), "widths_vram": symbol(linker, "sFontWidths")},
        "source_hashes": {name: digest((tree / name).read_bytes()) for name in
            ("Makefile", "baseroms/pal-1.1/config.yml", "src/code/z_message.c", "src/code/z_kanfont.c",
             "include/font.h", "include/message.h", "include/save.h", "assets/xml/textures/title_static_pal_n64.xml",
             "assets/xml/textures/do_action_static_pal.xml", "assets/xml/overlays/ovl_file_choose_pal_n64.xml")},
        "original_stock_limits": {"raw_message_bytes": 1280, "decoded_message_bytes": 200,
                                  "cached_character_cells": 120, "Font_size": 0xE188,
                                  "Font_msgBuf_offset": 0xDC88},
        "linker_map_sha256": digest(map_path.read_bytes()), "baseline_byte_identical_verified": True,
        "modified_rom_built": False, "adapter_implemented": False}
    catalog.update(region_profile=profile["id"], source_rom_sha256=PAL_ROM_SHA256,
                   extraction_status="lossless-whole-bank-roundtrip-proven")
    stock_metrics = metrics(banks["nes_font_static"], banks["code"], symbol(linker, "sFontWidths") - code_start)
    return catalog, profile, stock_metrics, {"english_table_raw_hex": raw_table.hex(),
        "other_language_pointer_tables_raw_hex": {name: data.hex() for name, data in pointer_tables.items()}}


def bind_all(catalog, usa_catalog, draft_files):
    us_index = {e["id"]: e for e in usa_catalog["entries"]}
    pal_index = {e["id"]: e for e in catalog["entries"]}
    drafts, inputs = [], []
    for path in draft_files:
        data = json.loads(path.read_text())
        if data.get("format") != "ootfa-translation-segments-v1":
            continue
        drafts.extend(validate_translation_segments(usa_catalog, data))
        inputs.append({"path": str(path.relative_to(ROOT)), "sha256": digest(path.read_bytes())})
    if len({d["id"] for d in drafts}) != len(drafts):
        raise ValueError("Duplicate draft IDs across files")
    accepted, refused, text_differences = [], [], []
    for draft in drafts:
        us, pal = us_index[draft["id"]], pal_index.get(draft["id"])
        bound, reasons = bind_draft(pal, us, draft)
        if reasons:
            refused.append({"id": draft["id"], "reasons": reasons,
                "US_controls": control_skeleton(us["source_tokens"]),
                "PAL_controls": control_skeleton(pal["source_tokens"]) if pal else None,
                "US_slot_skeleton": slot_skeleton(us["source_tokens"]),
                "PAL_slot_skeleton": slot_skeleton(pal["source_tokens"]) if pal else None,
                "US_texts": [t["text"] for t in us["source_tokens"] if t["type"] == "text"],
                "PAL_texts": [t["text"] for t in pal["source_tokens"] if t["type"] == "text"] if pal else None,
                "Persian_draft_texts": draft["texts"]})
        else:
            accepted.append(bound)
        if pal:
            old = [t["text"] for t in us["source_tokens"] if t["type"] == "text"]
            new = [t["text"] for t in pal["source_tokens"] if t["type"] == "text"]
            if old != new:
                text_differences.append({"id": draft["id"], "structurally_bound": bound is not None,
                                         "US_texts": old, "PAL_texts": new, "review": "human/source review required"})
    translations = {"format": "ootfa-translation-segments-v1", "entries": accepted,
                    "note": "Strict regional binding only; all remain drafts; no control migration or literary approval"}
    validate_translation_segments(catalog, translations)
    for entry in catalog["entries"]:
        match = next((d for d in accepted if d["id"] == entry["id"]), None)
        if match:
            texts = iter(match["texts"])
            entry["translation_tokens"] = [dict(t, text=next(texts)) if t["type"] == "text" else deepcopy(t)
                                            for t in entry["source_tokens"]]
            if control_skeleton(entry["translation_tokens"]) != control_skeleton(entry["source_tokens"]):
                raise AssertionError("Binding changed a control")
            entry["status"] = "draft-regionally-bound"
    report = {"format": "ootfa-pal11-draft-binding-report-v1", "draft_inputs": inputs,
        "draft_count": len(drafts), "bound_count": len(accepted), "refused_count": len(refused),
        "PAL_entries": len(pal_index), "US_entries": len(us_index),
        "PAL_only_ids": sorted(pal_index.keys() - us_index.keys()),
        "US_only_ids": sorted(us_index.keys() - pal_index.keys()), "refusals": refused,
        "source_text_differences": text_differences,
        "unbound_PAL_ids": sorted(pal_index.keys() - {d["id"] for d in accepted}),
        "rom_modified": False, "native_runtime_validated": False}
    return translations, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.resolve().is_relative_to(ROOT / "private"):
        parser.error("Choose a fresh private output directory")
    pal_path, us_path = ROOT / "private/base-pal-11.z64", ROOT / "private/base-us-10.z64"
    pal_rom, us_rom = pal_path.read_bytes(), us_path.read_bytes()
    if digest(us_rom) != US_ROM_SHA256:
        raise ValueError("US draft provenance needs the pinned original US ROM")
    catalog, profile, stock_metrics, raw_tables = extract(TREE, pal_rom)
    source_catalog = export_catalog(extract_english_messages(us_rom))
    drafts, report = bind_all(catalog, source_catalog, sorted((ROOT / "translations/fa").glob("*.json")))
    catalog["status"] = "partially-regionally-bound-drafts-not-ROM-ready"
    args.output.mkdir(parents=True)
    for name, data in (("catalog-eng.json", catalog), ("profile.json", profile),
                       ("stock-font-metrics.json", stock_metrics), ("raw-tables.json", raw_tables),
                       ("drafts-fa-bound.json", drafts), ("binding-report.json", report)):
        (args.output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    if digest(pal_path.read_bytes()) != PAL_ROM_SHA256 or digest(us_path.read_bytes()) != US_ROM_SHA256:
        raise ValueError("Protected original ROM changed during extraction")
    print(json.dumps({"output": str(args.output), "PAL_entries": report["PAL_entries"],
                      "bound": report["bound_count"], "refused": report["refused_count"],
                      "source_text_differences": len(report["source_text_differences"])}, indent=2))


if __name__ == "__main__":
    main()
