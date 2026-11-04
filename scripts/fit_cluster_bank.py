#!/usr/bin/env python3
"""Fit the pinned full draft bank using the opt-in cluster pipeline.

Retail source, generated textures, streams and detailed failures remain private.
This is a host fit gate, not a native build or a gameplay acceptance claim.
The historical native v6a2 source/build outputs are never modified.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ootfa.font_profile_v3 import compile_font_for_stream
from ootfa.messages import encode_message
from ootfa.stream import StreamError
from ootfa.stream_v5 import compile_stream, encode_stream, decode_stream, verify_escape_unused
from ootfa.translation import validate_translation_segments

BANK = ROOT / "translations/cluster-bank-20261103/dialogue-fa-drafts.json"
REVISIONS = BANK.with_name("fit-revisions.json")
CATALOG = ROOT / "private/messages-catalog.json"
SOURCE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"


def load_legacy_helpers():
    """Reuse audited pure geometry/control helpers, without rebinding globals."""
    spec = importlib.util.spec_from_file_location("ootfa_cluster_fit_helpers", ROOT / "native/oot_v6a2/prepare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def combine_cluster_atlases(normal, compact, normal_bytes, compact_bytes):
    """Deduplicate only cells with identical pixels AND recovered-row bearing."""
    cells, shifts, known, mapping = [], [], {}, {}
    for profile, font, data in (("normal", normal, normal_bytes), ("compact", compact, compact_bytes)):
        if len(data) != font["glyph_count"] * 128:
            raise ValueError("Atlas length differs from glyph metadata")
        if sorted(g["index"] for g in font["glyphs"]) != list(range(font["glyph_count"])):
            raise ValueError("Font atlas indices must be dense and unique")
        for glyph in font["glyphs"]:
            index = glyph["index"]
            shift = glyph.get("texture_shift_y", 0)
            if type(shift) is not int or not -16 <= shift <= 16:
                raise ValueError("Glyph row bearing exceeds bounded signed-byte contract")
            cell = data[index * 128:(index + 1) * 128]
            key = (cell, shift)
            if profile == "normal" or key not in known:
                known[key] = len(cells)
                cells.append(cell)
                shifts.append(shift)
            if profile == "compact":
                mapping[index] = known[key]
                if (cells[mapping[index]], shifts[mapping[index]]) != key:
                    raise ValueError("Atlas mapping changed pixels or recovered-row bearing")
    if len(cells) > 65536:
        raise ValueError("Combined atlas exceeds the unchanged16bit wire index")
    return b"".join(cells), mapping, shifts


def compile_profile(entry, draft, normal, compact, compact_map, metrics, helpers):
    failures = {}
    tokens, reflow = helpers.layout_tokens(entry)
    ocarina = any(t.get("name") == "OCARINA" for t in tokens)
    for label, font, options in (
        ("normal", normal, {}),
        ("compact", compact, dict(compact_layout=True, max_lines=4, line_height=14,
                                allow_choices=True, compact_icon_offset=2)),
        ("dense", compact, dict(compact_layout=True, max_lines=4, line_height=14,
                              allow_choices=True, compact_icon_offset=2, compact_height=63)),
    ):
        if ocarina and label != "compact":
            failures[label] = "OCARINA requires the compact header profile"
            continue
        try:
            result = compile_stream(tokens, draft["texts"], font, message_id=entry["id"],
                                    raw_limit=8192, stock_metrics=metrics,
                                    allow_ocarina=ocarina, **options)
        except StreamError as error:
            failures[label] = str(error)
            continue
        records = [deepcopy(r) for r in result.records if r["type"] != "padding"]
        expected = [t for t in tokens if t["type"] not in {"text", "padding"}]
        if helpers.source_controls(records) != expected:
            raise ValueError("Source controls changed: " + entry["id"])
        if label != "normal":
            for record in records:
                if record["type"] == "glyph":
                    record["glyph_index"] = compact_map[record["glyph_index"]]
        wire = encode_stream(records)
        if ((len(wire) + 3) & ~3) > 8192:
            failures[label] = "Aligned DMA exceeds8192"
            continue
        if encode_stream(decode_stream(wire)) != wire:
            raise ValueError("Wire roundtrip differs: " + entry["id"])
        value = result.to_dict()
        value.update(data_hex=wire.hex(), records=records, profile=label)
        value["report"]["declared_reflow"] = reflow
        return value, failures
    return None, failures


def fit(output: Path, font_size: int = 12):
    output = output.resolve()
    if not output.is_relative_to((ROOT / "private").resolve()):
        raise ValueError("Detailed fit output must remain under ignored private/")
    if output.exists():
        raise FileExistsError("Use a fresh output; prior fit evidence is immutable")
    provenance = json.loads(BANK.with_name("provenance.json").read_text())
    bank_bytes = BANK.read_bytes()
    if hashlib.sha256(bank_bytes).hexdigest() != provenance["sha256"]:
        raise ValueError("Pinned full draft bank differs")
    catalog = json.loads(CATALOG.read_text())
    helpers = load_legacy_helpers()
    original = helpers._checked(SOURCE / "src/code/z_message.c", helpers.MESSAGE_SHA)
    escape = verify_escape_unused(catalog)
    drafts = {e["id"]: e for e in validate_translation_segments(catalog, json.loads(bank_bytes))}
    revision_input = None
    if REVISIONS.exists():
        revision_bytes = REVISIONS.read_bytes()
        changes = validate_translation_segments(catalog, json.loads(revision_bytes))
        for change in changes:
            if change["id"] not in drafts:
                raise ValueError("Fit revision has no pinned original draft")
            drafts[change["id"]] = change
        revision_input = {"path": str(REVISIONS.relative_to(ROOT)),
                          "sha256": hashlib.sha256(revision_bytes).hexdigest(),
                          "messages": len(changes), "status": "draft-fit-revisions"}
    entries = [e for e in catalog["entries"] if not e.get("internal")]
    if len(entries) != 2114 or set(drafts) != {e["id"] for e in entries}:
        raise ValueError("Expected exact source-bound2114message draft coverage")
    for entry in entries:
        if hashlib.sha256(encode_message(entry["source_tokens"])).hexdigest() != drafts[entry["id"]]["source_sha256"]:
            raise ValueError("Source binding differs: " + entry["id"])
    output.mkdir(parents=True)
    lines = helpers.lines_for(entries, drafts)
    font_path = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"
    if font_size not in (11, 12):
        raise ValueError("Choose the measured11/12px cluster profile")
    normal = compile_font_for_stream(font_path, output / "font-normal", lines, max_pixel_size=font_size)
    compact = compile_font_for_stream(font_path, output / "font-compact", lines, max_pixel_size=font_size)
    atlas, compact_map, shifts = combine_cluster_atlases(normal, compact,
        (output / "font-normal/glyphs.i4").read_bytes(),
        (output / "font-compact/glyphs.i4").read_bytes())
    (output / "glyphs.i4").write_bytes(atlas)
    (output / "glyph-row-shifts.json").write_text(json.dumps(shifts) + "\n")
    metrics = helpers.legacy.derive_name_metrics((ROOT / "private/base-us-10.z64").read_bytes(), original)["metrics"]
    selected, refused, choices = [], [], []
    for entry in entries:
        value, failures = compile_profile(entry, drafts[entry["id"]], normal, compact, compact_map, metrics, helpers)
        if value is None:
            refused.append({"id": entry["id"], "reasons": failures})
            continue
        wire = bytes.fromhex(value["data_hex"])
        choices.extend(helpers.choice_metadata(entry["id"], value))
        (output / ("stream-" + entry["id"] + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
        selected.append({"id": entry["id"], "profile": value["profile"],
                         "raw_length": len(wire), "stream_sha256": hashlib.sha256(wire).hexdigest(),
                         "source_sha256": entry["source_sha256"], "earlier_failures": failures,
                         "report": value["report"]})
    report = {"format": "ootfa-cluster-full-bank-fit-v1", "status": "host-fit-only",
              "translation_provenance": provenance, "total": len(entries), "selected": len(selected),
              "fit_revision_input": revision_input,
              "refused": len(refused), "profiles": dict(Counter(e["profile"] for e in selected)),
              "pages": sum(len(e["report"]["pages"]) for e in selected), "choice_pages": len(choices),
              "normal_pixel_size": normal["pixel_size"], "compact_pixel_size": compact["pixel_size"],
              "glyph_count": len(atlas) // 128, "atlas_bytes": len(atlas),
              "row_shift_table_bytes": len(shifts), "row_shift_range": [min(shifts), max(shifts)],
              "compact_index_map": compact_map,
              "atlas_sha256": hashlib.sha256(atlas).hexdigest(), "escape_proof": escape,
              "source_controls_preserved": True, "wire_roundtrip_verified": True,
              "native_runtime_validated": False, "gameplay_validated": False,
              "human_approved": 0, "selected_messages": selected, "refused_messages": refused,
              "choices": choices}
    (output / "fit-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    summary = {k: v for k, v in report.items() if k not in {"selected_messages", "choices"}}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in {"refused_messages", "compact_index_map"}}, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--font-size", type=int, choices=(11, 12), default=12)
    args = parser.parse_args()
    fit(args.output, args.font_size)
