"""Generate original UI textures from logical Persian text with RAQM clusters.

Reconstructed source, 2026-10-28: the original Python file was not recoverable.
The shared v2 policy, preserved output manifests and static bytecode signatures
define the compatibility target; cached code was never imported or executed.
This source has its own hash and is not claimed to reproduce the lost source.
The BASIC renderer and all previous outputs remain unchanged.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unicodedata

from PIL import Image, ImageDraw, ImageFont, __version__ as PILLOW_VERSION, features

from . import ui_font as shared
from .font import FONT_SHA256
from .text import normalize_persian
from .ui_font import (UITextureError, pack_ia8, pack_ia16, unpack_ia8,
                      unpack_ia16, validate_entry)


POLICY_VERSION = "ootfa-simple-ui-raqm-v1"
_DIRECTION, _LANGUAGE = "rtl", "fa"
ORIGINAL_GENERATOR_SHA256 = "0fe31472f8da254a68eeb876e19b1630f677293f1a427f762e90ef06596da343"


def raqm_capabilities() -> dict:
    return {name: {"available": features.check_feature(name),
                   "version": features.version_feature(name)}
            for name in ("raqm", "harfbuzz", "fribidi")}


def require_raqm() -> dict:
    capabilities = raqm_capabilities()
    missing = [name for name, value in capabilities.items() if not value["available"]]
    if missing:
        raise UITextureError("raqm_capability", "Required RAQM shaping components unavailable",
                             {"missing": missing, "capabilities": capabilities})
    return capabilities


def _options(font_size: int, min_font_size: int | None, padding: int, align: str) -> int:
    minimum = font_size if min_font_size is None else min_font_size
    if any(type(value) is not int or not 8 <= value <= 128 for value in (font_size, minimum)) or minimum > font_size:
        raise ValueError("Font size range must satisfy 8 <= minimum <= requested <= 128")
    if type(padding) is not int or padding < 1:
        raise ValueError("Padding must be a positive integer")
    if align not in {"left", "center", "right"}:
        raise ValueError("Alignment must be left, center or right")
    return minimum


def _logical_line(text: str) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > 512:
        raise UITextureError("text", "Expected a nonempty logical line of at most 512 characters")
    logical = normalize_persian(text)
    if any(0xFB50 <= ord(char) <= 0xFDFF or 0xFE70 <= ord(char) <= 0xFEFF for char in logical):
        raise UITextureError("already_shaped", "RAQM requires logical characters, not Arabic presentation forms")
    if any(unicodedata.category(char) in {"Cc", "Zl", "Zp"}
           or (unicodedata.category(char) == "Cf" and char not in {"\u200c", "\u200d"})
           for char in logical):
        raise UITextureError("text_controls", "Expected one logical line without game, bidi or newline controls")
    return logical


def rasterize_text(text: str, size: tuple[int, int], font_path: Path, *, font_size: int = 14,
                   min_font_size: int | None = None, padding: int = 1,
                   align: str = "center") -> tuple[Image.Image, dict]:
    """Pass logical clusters once to RAQM and fit actual ink without rescaling."""
    capabilities = require_raqm()
    width, height = shared._size(size)
    minimum = _options(font_size, min_font_size, padding, align)
    if padding * 2 >= min(width, height):
        raise ValueError("Positive padding must leave a nonempty drawing area")
    logical = _logical_line(text)
    font_data = shared._font_bytes(font_path)
    glyph_text = logical.replace("\u200c", "").replace("\u200d", "")
    missing = shared._missing_glyphs(font_data, glyph_text)
    if missing:
        raise UITextureError("missing_glyph", "Pinned font lacks requested logical characters",
                             {"codepoints": missing})
    marks = [{"logical_index": index, "unicode": f"U+{ord(char):04X}"}
             for index, char in enumerate(logical) if unicodedata.combining(char)]
    shaping = {"direction": _DIRECTION, "language": _LANGUAGE}
    attempts = []
    for pixels in range(font_size, minimum - 1, -1):
        font = ImageFont.truetype(str(font_path), pixels, layout_engine=ImageFont.Layout.RAQM)
        if font.layout_engine != ImageFont.Layout.RAQM:
            raise UITextureError("raqm_fallback", "Pillow did not select the required RAQM layout engine")
        left, top, right, bottom = font.getbbox(logical, anchor="ls", **shaping)
        guard = pixels * 4 + 8
        scratch = Image.new("L", (max(1, right - left) + guard * 2,
                                  max(1, bottom - top) + guard * 2))
        origin = (guard - left, guard - top)
        ImageDraw.Draw(scratch).text(origin, logical, font=font, anchor="ls", fill=255, **shaping)
        ink = scratch.getbbox()
        if ink is None:
            raise UITextureError("empty_ink", "Requested line has no visible ink")
        if ink[0] == 0 or ink[1] == 0 or ink[2] == scratch.width or ink[3] == scratch.height:
            raise UITextureError("raster_bounds", "Guarded RAQM raster touched its boundary; refusing possible clipping")
        ink_width, ink_height = ink[2] - ink[0], ink[3] - ink[1]
        fits = ink_width <= width - padding * 2 and ink_height <= height - padding * 2
        attempts.append({"font_size": pixels, "ink_size": [ink_width, ink_height], "fits": fits})
        if not fits:
            continue
        x = {"left": padding, "center": (width - ink_width) // 2,
             "right": width - padding - ink_width}[align]
        y = (height - ink_height) // 2
        alpha = Image.new("L", (width, height))
        alpha.paste(scratch.crop(ink), (x, y))
        image = Image.merge("LA", (Image.new("L", (width, height), 255), alpha))
        return image, {
            "logical": logical, "font_size": pixels, "combining_marks": marks,
            "layout_method": "logical_text_to_raqm", "direction": _DIRECTION, "language": _LANGUAGE,
            "manual_shaping": False, "manual_bidi": False, "capabilities": capabilities,
            "requested_font_size": font_size, "minimum_font_size": minimum, "padding": padding, "align": align,
            "raster_ink_bbox": list(alpha.getbbox()), "baseline_y": y + origin[1] - ink[1],
            "advance": float(font.getlength(logical, **shaping)), "attempts": attempts, "rescaled": False,
        }
    raise UITextureError("fit", "Logical RAQM text does not fit the requested font-size range without clipping or distortion",
                         {"canvas": [width, height], "padding": padding, "attempts": attempts})


def compile_catalog(catalog_path: Path, font_path: Path, output: Path, *, entry_ids: list[str] | None = None,
                    font_size: int = 14, min_font_size: int | None = None, padding: int = 1,
                    align: str = "center") -> dict:
    """Stage a fresh texture directory atomically; refuse existing output paths."""
    capabilities = require_raqm()
    minimum = _options(font_size, min_font_size, padding, align)
    catalog_bytes = catalog_path.read_bytes()
    catalog = json.loads(catalog_bytes)
    if not isinstance(catalog, dict) or (
            catalog.get("format"), catalog.get("language"), catalog.get("source_revision"),
            catalog.get("target_version"), catalog.get("target_region")) != (
            shared.CATALOG_FORMAT, "fa-IR", shared.SOURCE_REVISION, "ntsc-1.0", "US"):
        raise ValueError("Expected the version-bound fa-IR US1.0 UI label catalog")
    entries = catalog.get("entries")
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError("Catalog entries must be objects")
    identifiers = [entry.get("id") for entry in entries]
    if any(not isinstance(identifier, str) or not shared._IDENTIFIER.fullmatch(identifier)
           for identifier in identifiers):
        raise ValueError("Invalid catalog identifier")
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Catalog identifiers must be unique")
    if entry_ids is not None:
        if (not entry_ids or not all(isinstance(identifier, str) for identifier in entry_ids)
                or len(set(entry_ids)) != len(entry_ids) or set(entry_ids) - set(identifiers)):
            raise ValueError("Requested identifiers must be unique and present in the catalog")
        selected = set(entry_ids)
        entries = [entry for entry in entries if entry["id"] in selected]
    shared._font_bytes(font_path)
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new output directory; existing artifacts are not overwritten")
    manifest = {
        "format": "ootfa-ui-textures-v1", "policy": POLICY_VERSION, "base_asset_policy": shared.POLICY_VERSION,
        "implemented": False, "rom_modified": False, "in_game_review": "unrun", "visual_review": "unrun",
        "source_revision": shared.SOURCE_REVISION, "catalog_sha256": hashlib.sha256(catalog_bytes).hexdigest(),
        "font_sha256": FONT_SHA256, "font_name": "Vazirmatn Regular",
        "generator": {"module": "ootfa.ui_font_raqm", "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      "shared_ui_font_sha256": hashlib.sha256(Path(shared.__file__).read_bytes()).hexdigest(),
                      "provenance": "reconstructed-source-2026-10-28",
                      "unrecovered_original_sha256": ORIGINAL_GENERATOR_SHA256},
        "renderer": {"pillow": PILLOW_VERSION, "freetype": features.version_module("freetype2"),
                     "layout_engine": "RAQM", "layout_method": "logical_text_to_raqm",
                     "direction": _DIRECTION, "language": _LANGUAGE, "manual_shaping": False,
                     "manual_bidi": False, "capabilities": capabilities},
        "sizing": {"requested_font_size": font_size, "minimum_font_size": minimum,
                   "padding": padding, "align": align, "rescaling": False}, "entries": [],
    }
    reports = []
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ootfa-ui-raqm-", dir=output.parent) as temporary:
        staged = Path(temporary) / "textures"
        staged.mkdir()
        for entry in entries:
            identifier = entry["id"]
            try:
                validate_entry(entry)
                render = entry["render"]
                image, metrics = rasterize_text(entry.get("target"), (render["width"], render["height"]), font_path,
                                                font_size=font_size, min_font_size=min_font_size,
                                                padding=padding, align=align)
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
                "source_refs": entry["source_refs"], "metrics": metrics, "encoded_ink_bbox": list(encoded_bounds),
                "binary": {"path": binary_name, "bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest()},
                "png": {"path": png_name, "sha256": hashlib.sha256((staged / png_name).read_bytes()).hexdigest(),
                        "decoded_from_binary": True},
            }
            manifest["entries"].append(record)
            reports.append({"id": identifier, "status": "generated", "font_size": metrics["font_size"],
                            "ink_bbox": record["encoded_ink_bbox"], "attempts": metrics["attempts"]})
        summary = {"selected": len(entries), "generated": len(manifest["entries"]),
                   "refused": sum(row["status"] == "refused" for row in reports),
                   "refusal_reasons": dict(sorted(Counter(row["code"] for row in reports
                                                           if row["status"] == "refused").items()))}
        manifest["summary"] = summary
        report = {"format": "ootfa-ui-fit-report-v1", "policy": POLICY_VERSION,
                  "catalog_sha256": manifest["catalog_sha256"], "font_sha256": FONT_SHA256,
                  "renderer": manifest["renderer"], "sizing": manifest["sizing"],
                  "summary": summary, "entries": reports}
        shared._write_json(staged / "fit-report.json", report)
        manifest["fit_report_sha256"] = hashlib.sha256((staged / "fit-report.json").read_bytes()).hexdigest()
        shared._write_json(staged / "manifest.json", manifest)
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
    parser.add_argument("--font-size", type=int, default=14)
    parser.add_argument("--min-font-size", type=int)
    parser.add_argument("--padding", type=int, default=1)
    parser.add_argument("--align", choices=("left", "center", "right"), default="center")
    args = parser.parse_args(argv)
    try:
        manifest = compile_catalog(args.catalog, args.font, args.output, entry_ids=args.ids,
                                   font_size=args.font_size, min_font_size=args.min_font_size,
                                   padding=args.padding, align=args.align)
    except (OSError, ValueError, TypeError) as error:
        print(f"ootfa-ui-font-raqm: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest["summary"], sort_keys=True))
    print("Reconstructed authoring source only; no ROM modified or in-game validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
