"""Opt-in cluster atlas, keeping unmarked v2 cells and the 16x16 I4 ABI.

Marked contextual bases use RAQM/HarfBuzz mark/mkmk attachment, never detached
mark boxes. The v2 BASIC baseline, glyph metrics and pixels are retained for
unmarked entries. Composites append after the unchanged ordinary glyph bank.
Unsupported/out-of-cell clusters fail closed without shrinking the whole font.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, __version__ as PILLOW_VERSION, features

from .font import FONT_SHA256, pack_i4, unpack_i4
from .shaping_v3 import (POLICY as SHAPING_POLICY, base_glyphs, visual_glyphs,
                         cluster_glyph_bank, validate_glyph_key, raster_source)
from .font_profile_v2 import rasterize_cell as rasterize_unmarked_cell
from .ui_font import _missing_glyphs

POLICY = "ootfa-vazirmatn-cluster-i4-v3"
MARK_FEATURES = ["-liga", "-rlig", "-calt", "-clig"]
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
    """Raster one contextual cluster using real OpenType mark/mkmk positioning.

    ``font`` is the legacy BASIC font. Marked clusters obtain a same-size RAQM
    face; their advance remains the BASIC base advance so the old join geometry
    is retained. Ink bearings include the attached marks, with no rescaling.
    """
    validate_glyph_key(char)
    if len(char) == 1:
        return rasterize_unmarked_cell(font, char, baseline, coverage_gamma=coverage_gamma)
    if type(baseline) is not int:
        raise ValueError("Expected integer baseline")
    if not features.check_feature("raqm"):
        raise ValueError("Cluster rendering requires RAQM/HarfBuzz with mark attachment")
    raqm = ImageFont.truetype(font.path, font.size, layout_engine=ImageFont.Layout.RAQM)
    options = dict(direction="rtl", language="fa", features=MARK_FEATURES)
    source = raster_source(char)
    left, top, right, bottom = raqm.getbbox(source, anchor="ls", **options)
    shift = -min(0, left)
    shift_y = min(max(0, -top - baseline), 16 - bottom - baseline)
    if right + shift > 16 or top + baseline + shift_y < 0 or bottom + baseline + shift_y > 16:
        raise ValueError(f"Actual cluster font bounds exceed the 16x16 glyph cell: {char!r}")
    # A guard canvas independently detects any ink the reported bbox omitted.
    guard = Image.new("L", (48, 48))
    ImageDraw.Draw(guard).text((16 + shift, 16 + baseline + shift_y), source,
                              font=raqm, fill=255, anchor="ls", **options)
    bounds = guard.getbbox()
    if bounds and (bounds[0] < 16 or bounds[1] < 16 or bounds[2] > 32 or bounds[3] > 32):
        raise ValueError(f"Actual cluster ink exceeds the 16x16 glyph cell: {char!r}")
    cell = guard.crop((16, 16, 32, 32))
    packed = strengthen_i4(pack_i4(cell), coverage_gamma)
    quantized = unpack_i4(packed)
    return packed, {"character": char, "unicode": " ".join(f"U+{ord(c):04X}" for c in char),
                    "advance": float(font.getlength(char[0])), "texture_shift_x": shift,
                    "texture_shift_y": shift_y,
                    "ink_bbox": list(quantized.getbbox()) if quantized.getbbox() else None,
                    "cluster_codepoints": [f"U+{ord(c):04X}" for c in char],
                    "raster_source": source,
                    "layout_engine": "RAQM-HarfBuzz-mark-mkmk"}


def compile_font(font_path: Path, output: Path, lines: list[str], *, max_pixel_size: int = 14,
                 coverage_gamma: float = RECOMMENDED_GAMMA) -> dict:
    """Export the existing atlas schema with explicit v2 provenance and shaping."""
    if type(max_pixel_size) is not int or not 6 <= max_pixel_size <= 14:
        raise ValueError("Font maximum pixel size must be an integer in 6..14")
    strengthen_i4(b"", coverage_gamma)
    data = font_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FONT_SHA256:
        raise ValueError("Expected the bundled, checksum-verified Vazirmatn Regular font")
    shaped_lines = [[key for key, _ in visual_glyphs(line)] for line in lines]
    keys = base_glyphs().union(*(cluster_glyph_bank(line) for line in lines))
    ordinary = sorted((key for key in keys if len(key) == 1), key=ord)
    composites = sorted(key for key in keys if len(key) > 1)
    glyphs = ordinary + composites
    if len(glyphs) > 65536:
        raise ValueError("Glyph bank exceeds the unchanged 16-bit wire index")
    missing = _missing_glyphs(data, "".join(glyphs))
    if missing:
        raise ValueError("Pinned font lacks glyphs: " + ", ".join(missing))
    attempts = []
    for pixels in range(max_pixel_size, 5, -1):
        font = ImageFont.truetype(str(font_path), pixels, layout_engine=ImageFont.Layout.BASIC)
        bounds = [font.getbbox(c, anchor="ls") for c in ordinary]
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
        "geometry_policy": "unscaled-v2-BASIC-base-metrics-RAQM-composite-attachment",
        "cluster_policy": "Arabic-base-plus-at-most-two-distinct-supported-marks",
        "ordinary_glyph_count": len(ordinary), "composite_glyph_count": len(composites),
        "renderer": {"pillow": PILLOW_VERSION, "freetype": features.version_module("freetype2"),
                     "layout_engine": "BASIC-unmarked-RAQM-clusters",
                     "raqm": features.version_feature("raqm"),
                     "harfbuzz": features.version_feature("harfbuzz"),
                     "cluster_language": "fa", "cluster_direction": "rtl",
                     "cluster_features": MARK_FEATURES}, "size_attempts": attempts,
        "lines": [{"logical": logical, "visual": "".join(visual)} for logical, visual in zip(lines, shaped_lines)],
    }
    width = max([320] + [round(sum(font.getlength(c[0]) for c in s)) + 32 for s in shaped_lines])
    preview = Image.new("L", (width, max(1, len(shaped_lines)) * 28 + 20))
    by_char = {e["character"]: e for e in entries}
    for row, line in enumerate(shaped_lines):
        x = width - 16 - sum(font.getlength(c[0]) for c in line)
        for char in line:
            entry = by_char[char]
            cell = unpack_i4(bytes(textures[entry["offset"]:entry["offset"] + 128]))
            pos = (round(x) - entry["texture_shift_x"], 10 + row * 28 - entry.get("texture_shift_y", 0))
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
        glyphs = cluster_glyph_bank(line)
        if glyphs - known:
            representatives.append(line)
            known.update(glyphs)
    return compile_font(font_path, output, [*representatives, ascii_line],
                        max_pixel_size=max_pixel_size, coverage_gamma=coverage_gamma)
