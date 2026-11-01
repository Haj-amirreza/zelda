#!/usr/bin/env python3
"""Bounded read-only audit of remaining pause headings and8px position label.

Do not infer a clean background from similar stone artwork. The SAVE donor has
an exact pixel-difference proof; the other page headings require their own.
This writes evidence only and leaves the accepted a2 compiler/assets unchanged.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops

from ootfa.ui_font import UITextureError
from ootfa.ui_font_raqm import rasterize_text
from ootfa.ui_textures_v2 import sha

ROOT = Path(__file__).resolve().parents[2]
TREE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"
FOLDER = TREE / "extracted/ntsc-1.0/assets/textures"
LAYOUTS = {
    "pause_heading.equipment": ["gPauseEquipment00Tex", "gPauseEquipment10ENGTex", "gPauseEquipment20Tex"],
    "pause_heading.items": [f"gPauseSelectItem{column}0ENGTex" for column in range(3)],
    "pause_heading.map": ["gPauseMap00Tex", "gPauseMap10ENGTex", "gPauseMap20Tex"],
    "pause_heading.quest": [f"gPauseQuestStatus{column}0ENGTex" for column in range(3)],
}


def run(output: Path) -> dict:
    if output.exists() or not output.resolve().is_relative_to((ROOT / "private").resolve()):
        raise ValueError("Choose a fresh private audit output")
    paths, images = {}, {}
    for path in FOLDER.glob("*/*.png"):
        with Image.open(path) as image:
            if image.size == (80, 32):
                symbol = path.name.split(".")[0]
                paths[symbol], images[symbol] = path, image.convert("LA")

    def compose(symbols):
        image = Image.new("LA", (240, 32))
        for column, symbol in enumerate(symbols):
            image.paste(images[symbol], (column * 80, 0))
        return image

    donor_symbols = ["gPauseSave00Tex", "gPauseGameOver10Tex", "gPauseSave20Tex"]
    donor = compose(donor_symbols)
    entries = []
    for label, symbols in LAYOUTS.items():
        original = compose(symbols)
        japanese = compose([symbol.replace("ENG", "JPN") for symbol in symbols])
        # Equal ENG/JPN pixels are a conservative known-background witness.
        known = [a == b for a, b in zip(original.getchannel("L").crop((0, 0, 240, 20)).getdata(),
                                      japanese.getchannel("L").crop((0, 0, 240, 20)).getdata())]
        changed_known = sum(a != b and witness for a, b, witness in zip(
            original.getchannel("L").crop((0, 0, 240, 20)).getdata(),
            donor.getchannel("L").crop((0, 0, 240, 20)).getdata(), known))
        central = images[symbols[1]].crop((0, 0, 80, 20))
        central_jpn = images[symbols[1].replace("ENG", "JPN")].crop((0, 0, 80, 20))
        witness = [a == b for a, b in zip(central.getchannel("L").getdata(), central_jpn.getchannel("L").getdata())]
        candidates = []
        for symbol, image in images.items():
            top = image.crop((0, 0, 80, 20))
            if top.getchannel("A").tobytes() != central.getchannel("A").tobytes():
                continue
            count = sum(a != b and known_pixel for a, b, known_pixel in zip(
                central.getchannel("L").getdata(), top.getchannel("L").getdata(), witness))
            candidates.append({"symbol": symbol, "changed_known_background_pixels": count})
        candidates.sort(key=lambda row: (row["changed_known_background_pixels"], row["symbol"]))
        exact = [row["symbol"] for row in candidates if row["changed_known_background_pixels"] == 0]
        expected_exact = sorted([symbols[1], symbols[1].replace("ENG", "JPN")])
        if sorted(exact) != expected_exact or changed_known == 0:
            raise ValueError("Audit result changed; reconsider clean donor availability: " + label)
        entries.append({"id": label, "physical_composition": "horizontal80+80+80;arrays-column-major-five-rows",
                        "source_symbols_left_to_right": symbols,
                        "source_png_sha256": {symbol: sha(paths[symbol]) for symbol in symbols},
                        "save_donor_top20_alpha_difference_bbox": ImageChops.difference(
                            original.getchannel("A"), donor.getchannel("A")).crop((0, 0, 240, 20)).getbbox(),
                        "save_donor_full_alpha_difference_bbox": ImageChops.difference(
                            original.getchannel("A"), donor.getchannel("A")).getbbox(),
                        "save_donor_changes_proven_background_pixels_in_top20": changed_known,
                        "central_tile_top20_alpha_matching_candidates": len(candidates),
                        "central_tile_clean_background_search_best": candidates[:6],
                        "zero_difference_candidates_are_both_text_bearing_language_variants": exact,
                        "decision": "refused;no-exact-clean-donor-in-bounded129-texture-search"})
    catalog = json.loads((ROOT / "translations/fa/ui-labels.json").read_text())
    position = next(e for e in catalog["entries"] if e["id"] == "pause.position")
    try:
        # Enlarging only by the required1px padding measures a zero-padding64x8
        # target. It never crops ink or rescales a rendered glyph.
        rasterize_text(position["target"], (66, 10), ROOT / "assets/fonts/Vazirmatn-Regular.ttf",
                       font_size=8, min_font_size=8, padding=1)
    except UITextureError as error:
        tiny = {"id": position["id"], "target": position["target"], "font_size": 8,
                "target_size": [64, 8], "effective_target_padding": 0, "rescaled": False,
                "fit_details": error.details, "decision": "refused;8px-font-has9px-actual-ink-height"}
    else:
        raise ValueError("Tiny fit changed; reconsider8px label eligibility")
    candidate = ROOT / "private/ui-v08-expanded-a2/manifest.json"
    result = {"format": "ootfa-ui-v08-remaining-bounded-audit", "source_revision": "14759abf9abb4295de142cdc1452998630ea70fb",
              "all_available80x32_pngs_searched": len(images), "top_band": [0, 0, 240, 20],
              "donor_png_sha256": {symbol: sha(paths[symbol]) for symbol in donor_symbols},
              "consumer_sha256": sha(TREE / "src/overlays/misc/ovl_kaleido_scope/z_kaleido_scope.c"),
              "entries": entries, "position": tiny, "accepted_a2_manifest_sha256": sha(candidate),
              "decision": "preserve-a2-and-its-six-explicit-refusals;no-a3-generated",
              "source_or_generated_assets_modified": False, "in_game_review": "unrun"}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps({"textures_searched": result["all_available80x32_pngs_searched"], "decision": result["decision"]}))
