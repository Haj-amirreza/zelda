"""Opt-in Vazirmatn atlas with stronger coverage and unchanged 16px geometry.

Strengthening happens *after* I4 quantization: every zero stays zero, every
nonzero stays nonzero, and full coverage stays full. Advances, bearings, dots,
holes, height and occupied bounds therefore remain byte-for-byte measurable.
This adjusts faint edge opacity; it is not a geometric stroke or a new font.
The legacy ``font.py`` and every completed v0.7 asset remain unchanged.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, __version__ as PILLOW_VERSION, features

from .font import FONT_SHA256, pack_i4, unpack_i4
from .shaping_v2 import POLICY as SHAPING_POLICY, base_glyphs, visual_line
from .ui_font import _missing_glyphs

POLICY = "ootfa-vazirmatn-i4-coverage-v2"
RECOMMENDED_GAMMA = 0.8


def strengthen_i4(packed: bytes, coverage_gamma: float = RECOMMENDED_GAMMA) -> bytes:
    """Increase edge coverage without adding, removing, or moving a pixel."""
    if (isinstance(coverage_gamma, bool) or not isinstance(coverage_gamma, (float, int))
            or not math.isfinite(coverage_gamma) or not 0.5 <= coverage_gamma <= 1.0):
        raise ValueError("Coverage gamma must be finite in 0.5..1.0")
    levels = [round(15 * (level / 15) ** coverage_gamma) for level in range(16)]
    return bytes((levels[b >> 4] << 4) | levels[b & 15] for b in packed)


def rasterize_cell(font: ImageFont.FreeTypeFont, char: str, baseline: int, *,
                   coverage_gamma: float = RECOMMENDED_GAMMA) -> tuple[bytes, dict]:
    """Build one supported 16x16 I4 cell using the game's legacy bearing rule.

    A caller generating a dynamic-name atlas can share the exact same font,
    baseline and nibble policy as dialogue. Use BASIC at actual 12ppem and
    baseline11 for the full pinned Persian+ASCII bank, without rescaling.
    """
    if not isinstance(char, str) or len(char) != 1 or type(baseline) is not int:
        raise ValueError("Expected one glyph character and integer baseline")
    left, top, right, bottom = font.getbbox(char, anchor="ls")
    shift = -min(0, left)
    if left + shift < 0 or right + shift > 16 or top + baseline < 0 or bottom + baseline > 16:
        raise ValueError("Actual font bounds exceed the 16x16 glyph cell")
    cell = Image.new("L", (16, 16))
    ImageDraw.Draw(cell).text((shift, baseline), char, font=font, fill=255, anchor="ls")
    packed = strengthen_i4(pack_i4(cell), coverage_gamma)
    quantized = unpack_i4(packed)
    return packed, {"character": char, "unicode": f"U+{ord(char):04X}",
                    "advance": float(font.getlength(char)), "texture_shift_x": shift,
                    "ink_bbox": list(quantized.getbbox()) if quantized.getbbox() else None}


def compile_font(font_path: Path, output: Path, lines: list[str], *, max_pixel_size: int = 14,
                 coverage_gamma: float = RECOMMENDED_GAMMA) -> dict:
    """Export the existing atlas schema with explicit v2 provenance and shaping."""
    if type(max_pixel_size) is not int or not 6 <= max_pixel_size <= 14:
        raise ValueError("Font maximum pixel size must be an integer in 6..14")
    strengthen_i4(b"", coverage_gamma)
    data = font_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FONT_SHA256:
        raise ValueError("Expected the bundled, checksum-verified Vazirmatn Regular font")
    shaped_lines = [visual_line(line) for line in lines]
    glyphs = sorted(base_glyphs().union(*map(set, shaped_lines)), key=ord)
    missing = _missing_glyphs(data, "".join(glyphs))
    if missing:
        raise ValueError("Pinned font lacks glyphs: " + ", ".join(missing))
    attempts = []
    for pixels in range(max_pixel_size, 5, -1):
        font = ImageFont.truetype(str(font_path), pixels, layout_engine=ImageFont.Layout.BASIC)
        bounds = [font.getbbox(c, anchor="ls") for c in glyphs]
        top, bottom = min(b[1] for b in bounds), max(b[3] for b in bounds)
        widest = max(max(0, b[2]) - min(0, b[0]) for b in bounds)
        fits = bottom - top <= 16 and widest <= 16
        attempts.append({"pixel_size": pixels, "height": bottom - top, "width": widest, "fits": fits})
        if fits:
            break
    else:
        raise ValueError("Glyphs do not fit 16x16 cells")
    baseline = -top
    entries, textures = [], bytearray()
    atlas = Image.new("L", (256, ((len(glyphs) + 15) // 16) * 16))
    for index, char in enumerate(glyphs):
        packed, entry = rasterize_cell(font, char, baseline, coverage_gamma=coverage_gamma)
        entry.update(index=index, offset=len(textures))
        entries.append(entry)
        textures.extend(packed)
        atlas.paste(unpack_i4(packed), ((index % 16) * 16, (index // 16) * 16))
    metadata = {
        "format": "ootfa-font-authoring-v1", "native_rom_ready": False,
        "policy": POLICY, "shaping_policy": SHAPING_POLICY, "font_sha256": FONT_SHA256,
        "pixel_size": pixels, "baseline": baseline, "cell": [16, 16],
        "texture_format": "I4", "glyph_count": len(entries), "glyphs": entries,
        "coverage_gamma": coverage_gamma, "coverage_operation": "quantize-then-monotone-nibble-LUT",
        "geometry_policy": "unscaled-original-BASIC-metrics-identical-nonzero-I4-support",
        "renderer": {"pillow": PILLOW_VERSION, "freetype": features.version_module("freetype2"),
                     "layout_engine": "BASIC-context-forms"}, "size_attempts": attempts,
        "lines": [{"logical": logical, "visual": visual} for logical, visual in zip(lines, shaped_lines)],
    }
    width = max([320] + [round(sum(font.getlength(c) for c in s)) + 32 for s in shaped_lines])
    preview = Image.new("L", (width, max(1, len(shaped_lines)) * 28 + 20))
    by_char = {e["character"]: e for e in entries}
    for row, line in enumerate(shaped_lines):
        x = width - 16 - sum(font.getlength(c) for c in line)
        for char in line:
            entry = by_char[char]
            cell = unpack_i4(bytes(textures[entry["offset"]:entry["offset"] + 128]))
            pos = (round(x) - entry["texture_shift_x"], 10 + row * 28)
            box = (pos[0], pos[1], pos[0] + 16, pos[1] + 16)
            preview.paste(ImageChops.lighter(preview.crop(box), cell), pos)
            x += entry["advance"]
    output.mkdir(parents=True, exist_ok=True)
    (output / "glyphs.i4").write_bytes(textures)
    (output / "font.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    atlas.save(output / "atlas.png")
    preview.save(output / "preview-native.png")
    preview.resize((width * 3, preview.height * 3), Image.Resampling.NEAREST).save(output / "preview.png")
    return metadata


def compile_font_for_stream(font_path: Path, output: Path, logical_lines: list[str], *,
                            max_pixel_size: int = 14, coverage_gamma: float = RECOMMENDED_GAMMA) -> dict:
    """Versioned counterpart to stream.compile_font_for_stream; never patches globals."""
    ascii_line = "".join(map(chr, range(32, 127)))
    known = base_glyphs() | set(ascii_line)
    representatives = []
    for line in logical_lines:
        glyphs = set(visual_line(line))
        if glyphs - known:
            representatives.append(line)
            known.update(glyphs)
    return compile_font(font_path, output, [*representatives, ascii_line],
                        max_pixel_size=max_pixel_size, coverage_gamma=coverage_gamma)
