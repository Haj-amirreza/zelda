#!/usr/bin/env python3
"""Generate a separate contextual name atlas; never alter the game font."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from ootfa.player_name import IDS, contextual_forms, shape

ROOT = Path(__file__).resolve().parents[2]
FONT_SHA256 = "b69fd4c680b8f3f225feabcc655a2c585d97627b8f5f5c0f9985e894069f3a56"


def pack_i4(image: Image.Image) -> bytes:
    pixels = list(image.getdata())
    return bytes(((pixels[i] // 17) << 4) | (pixels[i + 1] // 17) for i in range(0, 256, 2))


def generate(output: Path, font_path: Path = ROOT / "assets/fonts/Vazirmatn-Regular.ttf") -> dict:
    output = output.resolve()
    if not output.is_relative_to((ROOT / "private").resolve()):
        raise ValueError("Generated assets must stay under ignored private/")
    if output.exists():
        raise ValueError("Output must be fresh; refusing to overwrite")
    if hashlib.sha256(font_path.read_bytes()).hexdigest() != FONT_SHA256:
        raise ValueError("Pinned Vazirmatn Regular font differs")
    font = ImageFont.truetype(str(font_path), 12, layout_engine=ImageFont.Layout.BASIC)
    # A common origin preserves contextual joining bearings. Per-glyph centering
    # would break connections, notably Persian yeh initial/medial negative ink.
    baseline = 11
    textures, texture_ids, glyph_map, advances, inks, records, cells, origins = [], {}, [], [], [], [], [], []
    for id_, logical in enumerate(IDS):
        row = []
        for form, char in enumerate(contextual_forms(logical)):
            cell = Image.new("L", (16, 16), 0)
            hidden = id_ in (0, 35)
            origin_x = 0
            if not hidden:
                bbox = font.getbbox(char, anchor="ls")
                origin_x = max(0, -bbox[0])
                if bbox and (origin_x + bbox[0] < 0 or origin_x + bbox[2] > 16 or
                             baseline + bbox[1] < 0 or baseline + bbox[3] > 16):
                    raise ValueError(f"Contextual glyph exceeds cell: id={id_} form={form} bbox={bbox}")
                ImageDraw.Draw(cell).text((origin_x, baseline), char, font=font, fill=255, anchor="ls")
            # Quantize before deduplicating and before recording real ink.
            cell = cell.point(lambda p: (p // 17) * 17)
            advance = 0 if hidden else round(font.getlength(char))
            if not 0 <= advance <= 16:
                raise ValueError("Invalid bounded glyph advance")
            payload = pack_i4(cell)
            if payload not in texture_ids:
                texture_ids[payload] = len(textures)
                textures.append(payload)
            glyph_map.append(texture_ids[payload])
            origins.append(origin_x)
            row.append(advance)
            ink = cell.getbbox() or (0, 0, 0, 0)
            inks.append(ink)
            records.append({"id": id_, "logical": logical, "form": form, "visual": char,
                            "code": id_ * 4 + form, "texture": glyph_map[-1], "advance": advance,
                            "ink": list(ink), "origin_x": origin_x})
            cells.append(cell)
        advances.append(row)
    output.mkdir(parents=True)
    binary = b"".join(textures)
    (output / "atlas.i4").write_bytes(binary)
    lines = ["/* Generated name-only contextual atlas. Font/provenance in manifest.json. */",
             "static const unsigned char sOotfaNameAdvance[103][4] = {",
             *["    {" + ", ".join(map(str, row)) + "}," for row in advances], "};",
             "static const unsigned short sOotfaNameGlyphMap[412] = {",
             *["    " + ", ".join(map(str, glyph_map[i:i + 16])) + "," for i in range(0, 412, 16)], "};",
             "static const unsigned char sOotfaNameInk[412][4] = {",
             *["    {" + ", ".join(map(str, row)) + "}," for row in inks], "};",
             "static const unsigned char sOotfaNameOrigin[412] = {",
             *["    " + ", ".join(map(str, origins[i:i + 16])) + "," for i in range(0, 412, 16)], "};",
             f"static const unsigned long long sOotfaNameTextures[{len(textures)}][16] = {{"]
    for payload in textures:
        lines.append("    {" + ",".join(f"0x{int.from_bytes(payload[i:i+8], 'big'):016X}ULL" for i in range(0,128,8)) + "},")
    lines += ["};", "static const unsigned char* OotfaName_Texture(unsigned short code) {",
              "    if (code >= 412) code = 0;",
              "    return (const unsigned char*)sOotfaNameTextures[sOotfaNameGlyphMap[code]];", "}"]
    # Keyboard controls use explicit icons: a gap between bars for ZWNJ, a
    # bottom bracket for ordinary space. Neither icon enters the saved name.
    for symbol, kind in (("Zwnj", "gap"), ("Space", "bracket")):
        control = Image.new("L", (16, 16), 0)
        draw = ImageDraw.Draw(control)
        if kind == "gap":
            draw.line((3, 5, 3, 11), fill=255)
            draw.line((12, 5, 12, 11), fill=255)
            draw.line((1, 8, 5, 8), fill=255)
            draw.line((10, 8, 14, 8), fill=255)
        else:
            draw.line((3, 8, 3, 11, 12, 11, 12, 8), fill=255)
        payload = pack_i4(control)
        lines.append(f"static const unsigned long long sOotfaName{symbol}Key[16] = {{" +
                     ",".join(f"0x{int.from_bytes(payload[i:i+8], 'big'):016X}ULL" for i in range(0,128,8)) + "};")
    (output / "atlas.inc").write_text("\n".join(lines) + "\n")
    sheet = Image.new("L", (16 * 16, 16 * ((len(cells) + 15) // 16)), 0)
    for index, cell in enumerate(cells):
        sheet.paste(cell, ((index % 16) * 16, (index // 16) * 16))
    sheet.save(output / "atlas.png")
    names = ["علی", "کیان", "پریا", "ییی", "ی\u200cی", "ابپتثجچح", "علیK8", "K8علی", "آرمان", "fTj"]
    preview = Image.new("L", (160, len(names) * 20), 0)
    for index, name in enumerate(names):
        run = shape(name, advances)
        for glyph in run.glyphs:
            preview.paste(Image.frombytes("L", (16, 16), bytes(
                (n * 17 for b in textures[glyph_map[glyph.code]] for n in (b >> 4, b & 15)))),
                (8 + glyph.x - origins[glyph.code], index * 20), cells[glyph.code])
    preview.save(output / "name-preview.png")
    manifest = {"schema": "ootfa-persian-name-atlas-v1", "font_sha256": FONT_SHA256,
                "font_size": 12, "baseline": baseline, "origin_policy": "cell_x=pen_x-origin[code]", "cell": [16, 16],
                "format": "I4", "ids": list(IDS), "forms": ["isolated", "final", "initial", "medial"],
                "texture_count": len(textures), "texture_bytes": len(binary), "glyphs": records,
                "atlas_sha256": hashlib.sha256(binary).hexdigest(),
                "advances": advances, "preview_names": names,
                "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.output)
    print(json.dumps({k: result[k] for k in ("schema", "texture_count", "texture_bytes", "atlas_sha256")}))
