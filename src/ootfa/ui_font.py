"""Create original Persian UI text textures on blank canvases; never install them.

The catalog adapter deliberately supports only reviewed simple-text identities.
Font sizing is explicit, and PNG previews are decoded from the exported N64 bytes.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import unicodedata

from PIL import Image, ImageDraw, ImageFont, __version__ as PILLOW_VERSION, features

from .font import FONT_SHA256
from .text import normalize_persian, visual_line


SOURCE_REVISION = "14759abf9abb4295de142cdc1452998630ea70fb"
CATALOG_FORMAT = "ootfa-ui-labels-v1"
POLICY_VERSION = "ootfa-simple-ui-text-v1"
_IDENTIFIER = re.compile(r"[a-z][A-Za-z0-9_.-]{0,95}\Z")

# A group alone does not establish that an asset contains only text. Keep this
# identity/geometry allowlist separate from translation prose and review changes.
_SIMPLE: dict[str, tuple[str, int, int, str]] = {}
for _key, _symbol in {
    "select": "PleaseSelectAFile", "open": "OpenThisFile", "copy_source": "CopyWhichFile",
    "copy_destination": "CopyToWhichFile", "copy_confirm": "AreYouSure", "copied": "FileCopied",
    "erase_source": "EraseWhichFile", "erase_confirm": "AreYouSure2", "erased": "FileErased",
    "no_copy_source": "NoFileToCopy", "no_erase_source": "NoFileToErase", "no_empty_slot": "NoEmptyFile",
    "empty_slot": "FileEmpty", "used_slot": "FileInUse",
}.items():
    _SIMPLE[f"file_select.{_key}"] = (f"gFileSel{_symbol}ENGTex", 128, 16, "ia8")
for _key, _symbol in {
    "slot_1": "File1Button", "slot_2": "File2Button", "slot_3": "File3Button", "copy": "CopyButton",
    "erase": "EraseButton", "yes": "YesButton", "quit": "QuitButton", "options": "OptionsButton",
}.items():
    _SIMPLE[f"file_select.{_key}"] = (f"gFileSel{_symbol}ENGTex", 64, 16, "ia16")
for _key, _symbol, _width in (
    ("heading", "Options", 128), ("sound", "SOUND", 64), ("targeting", "ZTargeting", 64),
    ("brightness", "CheckBrightness", 96), ("stereo", "Stereo", 48), ("mono", "Mono", 48),
    ("headset", "Headset", 48), ("surround", "Surround", 48), ("switch", "Switch", 48), ("hold", "Hold", 48),
):
    _SIMPLE[f"options.{_key}"] = (f"gFileSel{_symbol}ENGTex", _width, 16, "ia8")
_SIMPLE["name_entry.name"] = ("gFileSelNameENGTex", 56, 16, "ia8")
_SIMPLE["name_entry.done"] = ("gFileSelENDButtonENGTex", 44, 16, "ia16")


class UITextureError(ValueError):
    """A reviewable refusal rather than a clipped or substituted texture."""

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


def _dimension(value: int, name: str) -> int:
    if type(value) is not int or not 1 <= value <= 2048:
        raise ValueError(f"{name} must be an integer between 1 and 2048")
    return value


def _size(size: tuple[int, int]) -> tuple[int, int]:
    if len(size) != 2:
        raise ValueError("Expected width and height")
    return _dimension(size[0], "width"), _dimension(size[1], "height")


def pack_ia8(image: Image.Image) -> bytes:
    """N64 IA8: high intensity nibble, low alpha nibble, row-major pixels."""
    raw = image.convert("LA").tobytes()
    return bytes((((raw[i] * 15 + 127) // 255) << 4) | ((raw[i + 1] * 15 + 127) // 255)
                 for i in range(0, len(raw), 2))


def unpack_ia8(data: bytes, size: tuple[int, int]) -> Image.Image:
    width, height = _size(size)
    if len(data) != width * height:
        raise ValueError("IA8 size mismatch")
    return Image.frombytes("LA", (width, height),
                           bytes(channel for pixel in data for channel in ((pixel >> 4) * 17, (pixel & 15) * 17)))


def pack_ia16(image: Image.Image) -> bytes:
    """N64 IA16: intensity byte then alpha byte, independent of host endian."""
    return image.convert("LA").tobytes()


def unpack_ia16(data: bytes, size: tuple[int, int]) -> Image.Image:
    width, height = _size(size)
    if len(data) != width * height * 2:
        raise ValueError("IA16 size mismatch")
    return Image.frombytes("LA", (width, height), bytes(data))


def _font_bytes(font_path: Path) -> bytes:
    data = font_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FONT_SHA256:
        raise UITextureError("font_pin", "Expected the bundled, checksum-verified Vazirmatn Regular font")
    return data


def _missing_glyphs(font_data: bytes, text: str) -> list[str]:
    """Read Unicode cmap 4/12 in the pinned TTF; refuse invisible .notdef substitution."""
    def u16(offset: int) -> int:
        return struct.unpack_from(">H", font_data, offset)[0]

    cmap = None
    for index in range(u16(4)):
        offset = 12 + index * 16
        if font_data[offset:offset + 4] == b"cmap":
            cmap = struct.unpack_from(">I", font_data, offset + 8)[0]
            break
    if cmap is None:
        raise UITextureError("font_cmap", "Pinned font has no Unicode character map")
    subtables = []
    for index in range(u16(cmap + 2)):
        platform, encoding, relative = struct.unpack_from(">HHI", font_data, cmap + 4 + index * 8)
        if platform == 0 or (platform == 3 and encoding in {1, 10}):
            offset = cmap + relative
            if u16(offset) in {4, 12}:
                subtables.append(offset)

    def mapped(codepoint: int, offset: int) -> bool:
        if u16(offset) == 12:
            count = struct.unpack_from(">I", font_data, offset + 12)[0]
            for index in range(count):
                start, end, glyph = struct.unpack_from(">III", font_data, offset + 16 + index * 12)
                if start <= codepoint <= end:
                    return glyph + codepoint - start != 0
            return False
        if codepoint > 0xFFFF:
            return False
        count = u16(offset + 6) // 2
        ends = offset + 14
        starts = ends + 2 * count + 2
        deltas = starts + 2 * count
        ranges = deltas + 2 * count
        for index in range(count):
            start, end = u16(starts + index * 2), u16(ends + index * 2)
            if start <= codepoint <= end:
                delta = u16(deltas + index * 2)
                relative = u16(ranges + index * 2)
                glyph = codepoint if relative == 0 else u16(ranges + index * 2 + relative + (codepoint - start) * 2)
                return glyph != 0 and ((glyph + delta) & 0xFFFF) != 0
        return False

    return [f"U+{codepoint:04X}" for codepoint in sorted(set(map(ord, text)))
            if not any(mapped(codepoint, table) for table in subtables)]


def rasterize_text(text: str, size: tuple[int, int], font_path: Path, *, font_size: int = 14,
                   min_font_size: int | None = None, padding: int = 1, align: str = "center") -> tuple[Image.Image, dict]:
    """Shape one logical Persian line, render without scaling, and enforce padded ink bounds.

    The default requests exactly 14px. Passing min_font_size explicitly authorizes
    integer size fitting down to that floor. Combining marks need a verified
    cluster renderer and are refused; normalization never silently deletes them.
    """
    width, height = _size(size)
    minimum = font_size if min_font_size is None else min_font_size
    if any(type(value) is not int or not 8 <= value <= 128 for value in (font_size, minimum)) or minimum > font_size:
        raise ValueError("Font size range must satisfy 8 <= minimum <= requested <= 128")
    if type(padding) is not int or padding < 1 or padding * 2 >= min(width, height):
        raise ValueError("Positive padding must leave a nonempty drawing area")
    if align not in {"left", "center", "right"}:
        raise ValueError("Alignment must be left, center or right")
    if not isinstance(text, str) or not text.strip() or len(text) > 512:
        raise UITextureError("text", "Expected a nonempty logical line of at most 512 characters")
    logical = normalize_persian(text)
    if any(0xFB50 <= ord(c) <= 0xFDFF or 0xFE70 <= ord(c) <= 0xFEFF for c in logical):
        raise UITextureError("already_shaped", "Catalog text must contain logical characters, not presentation forms")
    try:
        visual = visual_line(logical)
    except ValueError as error:
        raise UITextureError("text_controls", str(error)) from error
    marks = sorted({f"U+{ord(c):04X}" for c in logical if unicodedata.combining(c)})
    if marks:
        raise UITextureError("combining_marks", "Combining-mark placement needs a verified cluster renderer",
                             {"codepoints": marks})
    font_data = _font_bytes(font_path)
    missing = _missing_glyphs(font_data, visual)
    if missing:
        raise UITextureError("missing_glyph", "Pinned font lacks requested visual characters", {"codepoints": missing})
    attempts = []
    for pixels in range(font_size, minimum - 1, -1):
        font = ImageFont.truetype(str(font_path), pixels, layout_engine=ImageFont.Layout.BASIC)
        left, top, right, bottom = font.getbbox(visual, anchor="ls")
        guard = pixels * 4 + 8
        scratch = Image.new("L", (max(1, right - left) + guard * 2, max(1, bottom - top) + guard * 2))
        origin = (guard - left, guard - top)
        ImageDraw.Draw(scratch).text(origin, visual, font=font, anchor="ls", fill=255)
        ink = scratch.getbbox()
        if ink is None:
            raise UITextureError("empty_ink", "Requested line has no visible ink")
        if ink[0] == 0 or ink[1] == 0 or ink[2] == scratch.width or ink[3] == scratch.height:
            raise UITextureError("raster_bounds", "Guarded raster touched its boundary; refusing possible clipping")
        ink_width, ink_height = ink[2] - ink[0], ink[3] - ink[1]
        fits = ink_width <= width - padding * 2 and ink_height <= height - padding * 2
        attempts.append({"font_size": pixels, "ink_size": [ink_width, ink_height], "fits": fits})
        if not fits:
            continue
        x = {"left": padding, "center": (width - ink_width) // 2, "right": width - padding - ink_width}[align]
        y = (height - ink_height) // 2
        alpha = Image.new("L", (width, height))
        alpha.paste(scratch.crop(ink), (x, y))
        image = Image.merge("LA", (Image.new("L", (width, height), 255), alpha))
        return image, {
            "logical": logical, "visual": visual, "font_size": pixels,
            "requested_font_size": font_size, "minimum_font_size": minimum, "padding": padding, "align": align,
            "raster_ink_bbox": list(alpha.getbbox()), "baseline_y": y + origin[1] - ink[1],
            "advance": float(font.getlength(visual)), "attempts": attempts, "rescaled": False,
        }
    raise UITextureError("fit", "Text does not fit the requested font-size range without clipping or distortion",
                         {"canvas": [width, height], "padding": padding, "attempts": attempts})


def validate_entry(entry: dict) -> None:
    """Require known plain-text asset identity, current geometry, and certain active status."""
    if entry.get("active_label") is not True:
        raise UITextureError("inactive_or_uncertain", "Only explicitly active labels are eligible")
    identifier = entry.get("id")
    if identifier not in _SIMPLE:
        raise UITextureError("scope", "Asset is outside the reviewed simple-text allowlist")
    if (entry.get("group") != identifier.split(".")[0] or entry.get("status") != "draft"
            or entry.get("implemented") is not False or entry.get("source_basis") != "source_identifier_and_callsite"):
        raise UITextureError("metadata", "Expected an unimplemented draft in its original catalog group")
    render = entry.get("render", {})
    symbol, width, height, fmt = _SIMPLE[identifier]
    if render.get("kind") != "texture" or (render.get("format"), render.get("width"), render.get("height")) != (fmt, width, height):
        raise UITextureError("geometry", "Asset format or dimensions differ from reviewed metadata")
    refs = entry.get("source_refs", [])
    if not isinstance(refs, list) or not all(isinstance(ref, dict) and isinstance(ref.get("path"), str) for ref in refs):
        raise UITextureError("metadata", "Expected structured source references")
    if any(ref.get("related_symbols") for ref in refs):
        raise UITextureError("composite", "Tiled or multi-asset labels need a metadata-aware compositor")
    assets = [ref for ref in refs if isinstance(ref, dict) and ref.get("path", "").endswith(".xml")]
    if len(assets) != 1 or (assets[0].get("path"), assets[0].get("asset_file"), assets[0].get("symbol")) != (
            "assets/xml/textures/title_static.xml", "title_static", symbol):
        raise UITextureError("asset_identity", "Expected one reviewed title_static plain-text asset")


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compile_catalog(catalog_path: Path, font_path: Path, output: Path, *, entry_ids: list[str] | None = None,
                    font_size: int = 14, min_font_size: int | None = None, padding: int = 1,
                    align: str = "center") -> dict:
    """Write a new directory of original Persian bytes/decoded PNGs and fit/refusal reports.

    Unsupported catalog rows are recorded without emitting textures. Existing
    outputs are never overwritten. No source assets or ROM are opened.
    """
    catalog_bytes = catalog_path.read_bytes()
    catalog = json.loads(catalog_bytes)
    if (catalog.get("format"), catalog.get("language"), catalog.get("source_revision"),
            catalog.get("target_version"), catalog.get("target_region")) != (
            CATALOG_FORMAT, "fa-IR", SOURCE_REVISION, "ntsc-1.0", "US"):
        raise ValueError("Expected the version-bound fa-IR US1.0 UI label catalog")
    entries = catalog.get("entries")
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError("Catalog entries must be objects")
    identifiers = [entry.get("id") for entry in entries]
    if any(not isinstance(identifier, str) or not _IDENTIFIER.fullmatch(identifier) for identifier in identifiers):
        raise ValueError("Invalid catalog identifier")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Catalog identifiers must be unique")
    if entry_ids is not None:
        if not entry_ids or len(set(entry_ids)) != len(entry_ids) or set(entry_ids) - set(identifiers):
            raise ValueError("Requested identifiers must be unique and present in the catalog")
        selected = set(entry_ids)
        entries = [entry for entry in entries if entry["id"] in selected]
    _font_bytes(font_path)
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new output directory; existing artifacts are not overwritten")
    manifest = {
        "format": "ootfa-ui-textures-v1", "policy": POLICY_VERSION,
        "implemented": False, "rom_modified": False, "in_game_review": "unrun", "visual_review": "unrun",
        "source_revision": SOURCE_REVISION, "catalog_sha256": hashlib.sha256(catalog_bytes).hexdigest(),
        "font_sha256": FONT_SHA256, "font_name": "Vazirmatn Regular",
        "renderer": {"pillow": PILLOW_VERSION, "freetype": features.version_module("freetype2"),
                     "arabic_reshaper": version("arabic-reshaper"), "python_bidi": version("python-bidi"),
                     "layout_engine": "Pillow BASIC after logical shaping and bidi"},
        "sizing": {"requested_font_size": font_size, "minimum_font_size": min_font_size if min_font_size is not None else font_size,
                   "padding": padding, "align": align, "rescaling": False},
        "entries": [],
    }
    reports = []
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ootfa-ui-", dir=output.parent) as temporary:
        staged = Path(temporary) / "textures"
        staged.mkdir()
        for entry in entries:
            identifier = entry["id"]
            try:
                validate_entry(entry)
                render = entry["render"]
                image, metrics = rasterize_text(entry.get("target"), (render["width"], render["height"]), font_path,
                                                font_size=font_size, min_font_size=min_font_size, padding=padding, align=align)
            except UITextureError as error:
                reports.append({"id": identifier, "status": "refused", "code": error.code,
                                "reason": str(error), "details": error.details})
                continue
            fmt = render["format"]
            packed = pack_ia8(image) if fmt == "ia8" else pack_ia16(image)
            decoded = unpack_ia8(packed, image.size) if fmt == "ia8" else unpack_ia16(packed, image.size)
            encoded_bounds = decoded.getchannel("A").getbbox()
            if encoded_bounds is None:
                reports.append({"id": identifier, "status": "refused", "code": "empty_quantized_ink",
                                "reason": "Quantization removed all ink", "details": {}})
                continue
            binary_name, png_name = f"{identifier}.{fmt}", f"{identifier}.png"
            (staged / binary_name).write_bytes(packed)
            decoded.convert("RGBA").save(staged / png_name)
            record = {
                "id": identifier, "logical_sha256": hashlib.sha256(entry["target"].encode("utf-8")).hexdigest(),
                "logical": entry["target"], "render": {key: render[key] for key in ("format", "width", "height")},
                "source_refs": entry["source_refs"], "metrics": metrics,
                "encoded_ink_bbox": list(encoded_bounds),
                "binary": {"path": binary_name, "bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest()},
                "png": {"path": png_name, "sha256": hashlib.sha256((staged / png_name).read_bytes()).hexdigest(),
                        "decoded_from_binary": True},
            }
            manifest["entries"].append(record)
            reports.append({"id": identifier, "status": "generated", "font_size": metrics["font_size"],
                            "ink_bbox": record["encoded_ink_bbox"], "attempts": metrics["attempts"]})
        summary = {"selected": len(entries), "generated": len(manifest["entries"]),
                   "refused": sum(row["status"] == "refused" for row in reports),
                   "refusal_reasons": dict(sorted(Counter(row["code"] for row in reports if row["status"] == "refused").items()))}
        manifest["summary"] = summary
        report = {"format": "ootfa-ui-fit-report-v1", "policy": POLICY_VERSION,
                  "catalog_sha256": manifest["catalog_sha256"], "font_sha256": FONT_SHA256,
                  "sizing": manifest["sizing"], "summary": summary, "entries": reports}
        _write_json(staged / "fit-report.json", report)
        manifest["fit_report_sha256"] = hashlib.sha256((staged / "fit-report.json").read_bytes()).hexdigest()
        _write_json(staged / "manifest.json", manifest)
        if output.exists() or output.is_symlink():
            raise ValueError("Output appeared during generation; refusing to overwrite it")
        staged.rename(output)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--font-size", type=int, default=14, help="Exact requested size; no fitting unless --min-font-size is given")
    parser.add_argument("--min-font-size", type=int, help="Explicitly allow smaller integer sizes down to this floor (at least 8)")
    parser.add_argument("--padding", type=int, default=1)
    parser.add_argument("--align", choices=("left", "center", "right"), default="center")
    args = parser.parse_args(argv)
    try:
        manifest = compile_catalog(args.catalog, args.font, args.output, entry_ids=args.ids,
                                   font_size=args.font_size, min_font_size=args.min_font_size,
                                   padding=args.padding, align=args.align)
    except (OSError, ValueError, TypeError) as error:
        print(f"ootfa-ui-font: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest["summary"], sort_keys=True))
    print("Original Persian authoring textures only; no ROM modified, no in-game validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
