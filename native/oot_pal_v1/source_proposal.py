"""Validate PAL-specific source-hook locations; never install or patch source."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pal_catalog import ROOT, TREE


def describe_hooks(source: str, expected_sha256: str):
    if hashlib.sha256(source.encode()).hexdigest() != expected_sha256:
        raise ValueError("Source differs from the region-bound pristine hash")
    start = "#else\n        if (gSaveContext.language == LANGUAGE_ENG) {\n            Message_FindMessagePAL(play, textId);"
    boundary = "        } else if (gSaveContext.language == LANGUAGE_GER) {"
    if source.count(start) != 1:
        raise ValueError("Expected one exact PAL English load branch")
    first = source.index(start)
    last = source.index(boundary, first)
    english = source[first:last]
    if (english.count("Message_FindMessagePAL(play, textId);") != 1
            or english.count("_nes_message_data_staticSegmentRomStart") != 2
            or english.count("B_80121220->unk_64(&play->msgCtx.font)") != 1
            or "_ger_message_data_staticSegmentRomStart" in english
            or "_fra_message_data_staticSegmentRomStart" in english):
        raise ValueError("PAL English bank/callback contract differs")
    return {"format": "ootfa-pal11-source-proposal-v1", "implemented": False,
            "ROM_built": False, "source_sha256": expected_sha256,
            "english_branch_line": source[:first].count("\n") + 1,
            "english_branch_sha256": hashlib.sha256(english.encode()).hexdigest(),
            "lookup_function": "Message_FindMessagePAL", "language_gate": "ENG=0, credits=false, region-fitted selectedID=true",
            "N64_callback": "B_80121220->unk_64; the NTSC-English unk_68 replacement anchor does not apply",
            "preserve": ["GER bank and pointer table", "FRA bank and pointer table",
                         "shared NES IDs/typePos for all languages", "original credits", "PAL50Hz timer/VI code"],
            "future_hooks": ["PAL English raw DMA branch only", "English-only bounded decode precheck and atomic dynamic handlers",
                             "English-only positioned draw and cursor hooks", "region-derived font metrics and cache limits",
                             "PAL-aware saved-name/file-select/keyboard integration with a bounded RAM budget"],
            "blocked": ["structurally incompatible drafts need source/human review; see the binding report",
                        "no PAL stream fit/native adapter/readback or gameplay proof yet",
                        "US lazy name-atlas backend must be region-bound after its own validation"]}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if not args.evidence.resolve().is_relative_to(ROOT / "private"):
        parser.error("Output belongs in the private regional extraction directory")
    profile = json.loads((args.evidence / "profile.json").read_text())
    contract = describe_hooks((TREE / "src/code/z_message.c").read_text(), profile["source_hashes"]["src/code/z_message.c"])
    (args.evidence / "source-hook-proposal.json").write_text(json.dumps(contract, indent=2) + "\n")
    print(json.dumps({k: contract[k] for k in ("implemented", "ROM_built", "lookup_function", "english_branch_line")}, indent=2))


if __name__ == "__main__":
    main()
