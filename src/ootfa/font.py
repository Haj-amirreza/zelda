"""Vazirmatn authoring atlas and N64 I4 texture export, without ROM injection."""
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

from .text import base_glyphs, visual_line

FONT_SHA256 = "b69fd4c680b8f3f225feabcc655a2c585d97627b8f5f5c0f9985e894069f3a56"


def pack_i4(image: Image.Image) -> bytes:
    """Pack two 4-bit intensity pixels per byte, most significant nibble first."""
    pixels = list(image.convert("L").getdata())
    if len(pixels) % 2:
        raise ValueError("I4 requires an even number of pixels")
    return bytes(((pixels[i] * 15 + 127) // 255 << 4) |
                 ((pixels[i + 1] * 15 + 127) // 255)
                 for i in range(0, len(pixels), 2))


def unpack_i4(data: bytes, size: tuple[int, int] = (16, 16)) -> Image.Image:
    if len(data) * 2 != size[0] * size[1]:
        raise ValueError("I4 size mismatch")
    return Image.frombytes("L", size, bytes(v for b in data for v in ((b >> 4) * 17, (b & 15) * 17)))


def compile_font(font_path: Path, output: Path, lines: list[str], *, max_pixel_size: int = 14) -> dict:
    if type(max_pixel_size) is not int or not 6 <= max_pixel_size <= 14:
        raise ValueError('Font maximum pixel size must be an integer in 6..14')
    if hashlib.sha256(font_path.read_bytes()).hexdigest() != FONT_SHA256:
        raise ValueError("Expected the bundled, checksum-verified Vazirmatn Regular font")
    shaped_lines = [visual_line(line) for line in lines]
    glyphs = sorted(base_glyphs().union(*map(set, shaped_lines)), key=ord)
    # Combining marks require cluster-aware placement, not one texture per codepoint.
    import unicodedata
    if any(unicodedata.combining(c) for c in glyphs):
        raise ValueError("Combining marks need cluster rendering; remove diacritics from this experimental atlas")
    for font_size in range(max_pixel_size, 5, -1):
        font = ImageFont.truetype(str(font_path), font_size, layout_engine=ImageFont.Layout.BASIC)
        bounds = [font.getbbox(c, anchor="ls") for c in glyphs]
        top = min(b[1] for b in bounds)
        bottom = max(b[3] for b in bounds)
        if bottom - top <= 16 and all(max(0, b[2]) - min(0, b[0]) <= 16 for b in bounds):
            break
    else:
        raise ValueError("Glyphs do not fit 16x16 cells")
    baseline = -top
    output.mkdir(parents=True, exist_ok=True)
    atlas = Image.new("L", (16 * 16, ((len(glyphs) + 15) // 16) * 16))
    textures = bytearray()
    entries = []
    for index, char in enumerate(glyphs):
        cell = Image.new("L", (16, 16))
        left, _, _, _ = font.getbbox(char, anchor="ls")
        shift = -min(0, left)
        ImageDraw.Draw(cell).text((shift, baseline), char, font=font, fill=255, anchor="ls")
        packed = pack_i4(cell)
        quantized = unpack_i4(packed)
        atlas.paste(quantized, ((index % 16) * 16, (index // 16) * 16))
        entries.append({"unicode": f"U+{ord(char):04X}", "character": char,
                        "index": index, "offset": len(textures),
                        "advance": float(font.getlength(char)), "texture_shift_x": shift,
                        "ink_bbox": list(quantized.getbbox()) if quantized.getbbox() else None})
        textures.extend(packed)
    metadata = {
        "format": "ootfa-font-authoring-v1", "native_rom_ready": False,
        "warning": "Requires glyph mapping, expanded renderer, width handling and runtime RTL integration.",
        "font_sha256": FONT_SHA256, "pixel_size": font_size, "baseline": baseline,
        "cell": [16, 16], "texture_format": "I4", "glyph_count": len(entries),
        "glyphs": entries,
        "lines": [{"logical": logical, "visual": visual} for logical, visual in zip(lines, shaped_lines)],
    }
    (output / "glyphs.i4").write_bytes(textures)
    (output / "font.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    atlas.save(output / "atlas.png")
    # This preview uses the exported quantized cells and advances, not a different
    # high-resolution text renderer, so clipping/quantization remain visible.
    width = max([320] + [int(sum(font.getlength(c) for c in s)) + 32 for s in shaped_lines])
    preview = Image.new("L", (width, max(1, len(shaped_lines)) * 28 + 20))
    by_char = {e["character"]: e for e in entries}
    for row, line in enumerate(shaped_lines):
        x = width - 16 - sum(font.getlength(c) for c in line)
        for c in line:
            entry = by_char[c]
            cell = unpack_i4(textures[entry["offset"]:entry["offset"] + 128])
            pos = (round(x) - entry["texture_shift_x"], 10 + row * 28)
            box = (pos[0], pos[1], pos[0] + 16, pos[1] + 16)
            preview.paste(ImageChops.lighter(preview.crop(box), cell), pos)
            x += entry["advance"]
    preview.resize((width * 3, preview.height * 3), Image.Resampling.NEAREST).save(output / "preview.png")
    return metadata
