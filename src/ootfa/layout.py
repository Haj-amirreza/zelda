"""Compile offline plain lines into the portable C renderer's record format."""
import json
from pathlib import Path

from .text import visual_glyphs


def compile_layout(font_metadata: dict, lines: list[str], output: Path,
                   width: int = 256, line_height: int = 24) -> dict:
    if not 1 <= width <= 1024 or not 16 <= line_height <= 64:
        raise ValueError("Invalid layout dimensions")
    if len(lines) > 32:
        raise ValueError("At most 32 authoring lines; paginate game messages explicitly")
    by_char = {g["character"]: g for g in font_metadata["glyphs"]}
    records = []
    logical_base = 0
    for row, line in enumerate(lines):
        glyphs = visual_glyphs(line)
        if any(c not in by_char for c, _ in glyphs):
            raise ValueError("Layout uses glyphs absent from the font pack")
        x = 0.0
        positions = []
        ink_left = 0
        ink_right = 0
        for char, _ in glyphs:
            glyph = by_char[char]
            placed = round(x) - glyph["texture_shift_x"]
            positions.append(placed)
            if glyph["ink_bbox"] is not None:
                ink_left = min(ink_left, placed + glyph["ink_bbox"][0])
                ink_right = max(ink_right, placed + glyph["ink_bbox"][2])
            x += glyph["advance"]
        ink_right = max(ink_right, round(x))
        occupied = ink_right - ink_left
        if occupied > width:
            raise ValueError(f"Line {row + 1} is {occupied}px wide, exceeds {width}px; rephrase or split it")
        offset_x = width - ink_right
        for (char, logical), placed_x in zip(glyphs, positions):
            glyph = by_char[char]
            records.append({"glyph_index": glyph["index"], "x": placed_x + offset_x,
                            "y": row * line_height, "reveal_order": logical_base + logical})
        if glyphs:
            logical_base += max(i for _, i in glyphs) + 1
    if len(records) > 4096 or logical_base > 4096:
        raise ValueError("Layout exceeds native renderer limits")
    result = {"format": "ootfa-layout-v1", "native_rom_ready": False,
              "width": width, "line_height": line_height,
              "cluster_count": logical_base, "glyphs": records}
    output.mkdir(parents=True, exist_ok=True)
    (output / "layout.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    content = ["/* Generated authoring data; requires the OoT adapter. */",
               '#include "ootfa_renderer.h"',
               "static const OotfaGlyph ootfa_sample_glyphs[] = {"]
    for record in records:
        content.append("    {%d, %d, %d, %d}," % tuple(record[k] for k in
                       ("glyph_index", "x", "y", "reveal_order")))
    if not records:
        content.append("    {0, 0, 0, 0}, /* Empty-array storage only; count is zero. */")
    content.extend(["};", "static const OotfaLayout ootfa_sample_layout = {",
                    f"    ootfa_sample_glyphs, {len(records)}, {logical_base}", "};", ""])
    (output / "layout.h").write_text("\n".join(content), encoding="utf-8")
    return result
