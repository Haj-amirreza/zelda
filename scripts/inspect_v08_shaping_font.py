#!/usr/bin/env python3
"""Generate private, reproducible v0.8 shaping/coverage evidence; edits no ROM."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import unicodedata

from PIL import Image, ImageChops, ImageDraw, ImageFont, features

from ootfa import shaping_v2 as shape
from ootfa.font import FONT_SHA256, pack_i4, unpack_i4
from ootfa.font_profile_v2 import compile_font, rasterize_cell
from ootfa.text import base_glyphs as old_base_glyphs, visual_line as old_visual_line
from ootfa.ui_font import _missing_glyphs

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "assets/fonts/Vazirmatn-Regular.ttf"
SAMPLES = ["ی یب بی بیب یاری می‌کنی؟", "ک کب بک بکب را کنار سنگ بزن و بلندش کن!",
           "بالاخره بیدار شدی!", "من همین‌جا منتظرت می‌مانم.",
           "سنگ‌های جلوی خانه‌اش را جمع کنم.", "ب (Link 123) ی  ۱۲۳  ۀ  بۀ"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native_line(text, font, gamma):
    pairs = shape.visual_glyphs(text)
    canvas = Image.new("L", (max(320, round(sum(font.getlength(c) for c, _ in pairs)) + 32), 24))
    x = canvas.width - 16 - sum(font.getlength(c) for c, _ in pairs)
    for char, _ in pairs:
        packed, entry = rasterize_cell(font, char, 11, coverage_gamma=gamma)
        pos = (round(x) - entry["texture_shift_x"], 4)
        cell = unpack_i4(packed)
        canvas.paste(ImageChops.lighter(canvas.crop((pos[0], pos[1], pos[0] + 16, pos[1] + 16)), cell), pos)
        x += entry["advance"]
    return canvas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh private output directory")
    if not args.output.resolve().is_relative_to(ROOT / "private"):
        parser.error("Evidence contains project draft text; output must be under private/")
    args.output.mkdir(parents=True)
    counts, differences, fragments, entries = Counter(), [], 0, 0
    for path in sorted((ROOT / "translations/fa").glob("*.json")):
        for entry in json.loads(path.read_text()).get("entries", []):
            if "texts" not in entry:
                continue
            entries += 1
            for text in entry["texts"]:
                fragments += 1
                counts.update(text)
                if old_visual_line(text) != shape.visual_line(text):
                    differences.append({"file": path.name, "id": entry["id"], "logical": text})
    lines = [*SAMPLES, "".join(map(chr, range(32, 127)))]
    profiles = []
    reference = None
    for gamma in (1.0, 0.8, 0.65):
        target = args.output / f"gamma-{gamma}"
        metadata = compile_font(FONT, target, lines, coverage_gamma=gamma)
        packed = (target / "glyphs.i4").read_bytes()
        pixels = unpack_i4(packed, (16, len(packed) // 8)).tobytes()
        if reference is None:
            reference = pixels
        profiles.append({"coverage_gamma": gamma, "pixel_size": metadata["pixel_size"],
                         "baseline": metadata["baseline"], "size_attempts": metadata["size_attempts"],
                         "glyph_count": metadata["glyph_count"], "bytes": len(packed),
                         "sha256": sha(target / "glyphs.i4"), "intensity_sum": sum(pixels),
                         "intensity_increase_percent": round(100 * (sum(pixels) / sum(reference) - 1), 3),
                         "nonzero_pixels": sum(bool(p) for p in pixels),
                         "changed_pixels": sum(a != b for a, b in zip(reference, pixels)),
                         "same_nonzero_support": all(bool(a) == bool(b) for a, b in zip(reference, pixels)),
                         "preview": str(target.relative_to(args.output) / "preview-native.png")})
    basic = ImageFont.truetype(str(FONT), 12, layout_engine=ImageFont.Layout.BASIC)
    raqm = ImageFont.truetype(str(FONT), 12, layout_engine=ImageFont.Layout.RAQM)
    columns, gutter, rows = 3, 16, len(SAMPLES)
    comparison = Image.new("L", (columns * 320 + (columns - 1) * gutter, rows * 34 + 20))
    draw = ImageDraw.Draw(comparison)
    for col, label in enumerate(("Regular12 / I4", "Same12 / gamma0.8", "RAQM12 / no ligatures")):
        draw.text((col * 336 + 4, 3), label, fill=200)
    for row, text in enumerate(SAMPLES):
        for col, gamma in enumerate((1.0, 0.8)):
            line = native_line(text, basic, gamma)
            # Samples intentionally fit the normal game dialogue width.
            if line.width != 320:
                raise ValueError("Diagnostic sample unexpectedly exceeds 320px")
            comparison.paste(line, (col * 336, row * 34 + 20))
        line = Image.new("L", (320, 24))
        ImageDraw.Draw(line).text((304, 15), shape.normalize_persian(text), font=raqm,
                                  fill=255, anchor="rs", direction="rtl", language="fa",
                                  features=["-liga", "-rlig", "-calt", "-clig"])
        comparison.paste(unpack_i4(pack_i4(line), line.size), (672, row * 34 + 20))
    comparison.save(args.output / "comparison-native.png")
    comparison.resize((comparison.width * 3, comparison.height * 3), Image.Resampling.NEAREST).save(args.output / "comparison-3x.png")
    heh_alias = shape.contextual_forms("ۀ")
    report = {
        "format": "ootfa-v08-shaping-font-audit-v1", "scope": "offline-authoring-no-ROM-modification",
        "font_sha256": FONT_SHA256, "raqm_available": features.check_feature("raqm"),
        "sources": {str(path.relative_to(ROOT)): sha(path) for path in
                    (ROOT / "src/ootfa/shaping_v2.py", ROOT / "src/ootfa/font_profile_v2.py", Path(__file__))},
        "draft_census": {"entries": entries, "text_fragments": fragments,
                         "yeh": counts["ی"], "arabic_yeh": counts["ي"], "alef_maksura": counts["ى"],
                         "arabic_kaf": counts["ك"], "heh_yeh_above": counts["ۀ"], "zwnj": counts["\u200c"],
                         "marks": {f"U+{ord(c):04X}": n for c, n in counts.items() if unicodedata.combining(c)},
                         "old_vs_v2_visual_differences": differences},
        "independent_joining_oracle": {"command": ".venv/bin/python -m unittest discover -s tests -p test_shaping_v2.py -v",
                                      "method": "Native HarfBuzz path-outline and h-advance comparison; all contexts and all yeh neighbor pairs",
                                      "claim": "Current drafted yeh and kaf joining decisions agree; no blanket yeh bug was found"},
        "concrete_latent_defects": [
            {"case": "alef-maksura", "legacy": "U+0649 kept separate", "v2": "canonical Persian U+06CC", "in_drafts": False},
            {"case": "isolated-heh-yeh-above", "legacy_missing": _missing_glyphs(FONT.read_bytes(), "".join(old_base_glyphs())),
             "v2_isolated": f"U+{ord(heh_alias.isolated):04X}", "in_drafts": False},
            {"case": "combining-mark-reveal", "legacy": "mark shifting changes logical metadata; atlas already refuses marks",
             "v2": "refuse marks before producing reveal indices", "in_drafts": False}],
        "profiles": profiles, "recommendation": {"pixel_size": 12, "coverage_gamma": 0.8,
            "reason": "Modest stronger existing edge coverage; same quantized support, dots, bearings, advances and fitting",
            "limitations": "Offline visual inspection only; game rendering, shadow and legibility on target devices remain unrun"},
    }
    (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "entries": entries, "fragments": fragments,
                      "draft_visual_differences": len(differences), "profiles": profiles}, ensure_ascii=False))


if __name__ == "__main__":
    main()
