"""Bounded, source-bound Persian UI texture compiler for the v0.8 work tree.

The immutable 34 title_static labels are deliberately outside this compiler.
Logical text is passed once to RAQM; no image is resized to make it fit. Generated
assets and source inventories belong under private/ui-v08-* only.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tempfile
from xml.etree import ElementTree as ET

from PIL import Image, ImageChops, ImageFilter

from .ui_font import UITextureError
from .ui_font_raqm import rasterize_text

REVISION = "14759abf9abb4295de142cdc1452998630ea70fb"
CATALOG_SHA256 = "dceac76c0f3f57c3279b0a53795d1020c4a7ffd50b16876ab661aa0e66c10e81"
POLICY = "ootfa-ui-textures-v2-raqm-source-bound"
GROUPS = frozenset({"action", "hud", "pause", "pause_heading", "dungeon_heading",
                    "dungeon_floor", "game_over", "item", "map_point", "map_position", "place_title"})
BITS = {"ia4": 4, "i4": 4, "ia8": 8, "i8": 8, "ia16": 16}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def pack_texture(image: Image.Image, fmt: str) -> bytes:
    """Stock converter's truncation and nibble order, including IA4's 3+1 bits.

    This accepts actual intensity/alpha channels, not an alpha-only raster.
    IA4 antialias coverage must be carried by intensity because alpha is 1 bit.
    I4 has intensity only; passing white RGB with coverage in alpha is incorrect.
    """
    pixels = list(image.convert("LA").getdata())
    if fmt == "ia16":
        return bytes(channel for pixel in pixels for channel in pixel)
    if fmt == "ia8":
        return bytes(((i >> 4) << 4) | (a >> 4) for i, a in pixels)
    if fmt == "i8":
        return bytes(i for i, _ in pixels)
    if fmt not in {"ia4", "i4"} or len(pixels) % 2:
        raise ValueError("Expected an even pixel count and a supported intensity format")
    nibbles = [((i >> 5) << 1) | int(a != 0) if fmt == "ia4" else i >> 4 for i, a in pixels]
    return bytes((nibbles[n] << 4) | nibbles[n + 1] for n in range(0, len(nibbles), 2))


def unpack_texture(data: bytes, size: tuple[int, int], fmt: str) -> Image.Image:
    if fmt not in BITS or len(data) * 8 != size[0] * size[1] * BITS[fmt]:
        raise ValueError("Texture dimensions and byte count differ")
    if fmt == "ia16":
        return Image.frombytes("LA", size, data)
    pixels = []
    for value in data:
        if fmt == "ia8":
            pixels.append(((value >> 4) * 17, (value & 15) * 17))
        elif fmt == "i8":
            pixels.append((value, value))
        else:
            for nibble in (value >> 4, value & 15):
                if fmt == "ia4":
                    i = nibble & 14
                    pixels.append(((i << 4) | (i << 1) | (i >> 2), (nibble & 1) * 255))
                else:
                    pixels.append((nibble * 17, nibble * 17))
    image = Image.new("LA", size)
    image.putdata(pixels)
    return image


def split_horizontal(image: Image.Image, widths: list[int]) -> list[Image.Image]:
    if not widths or any(type(w) is not int or w <= 0 for w in widths) or sum(widths) != image.width:
        raise ValueError("Tile widths must exactly cover the composed raster")
    x, tiles = 0, []
    for width in widths:
        tiles.append(image.crop((x, 0, x + width, image.height)))
        x += width
    return tiles


def stock_converter(tree: Path):
    path = tree / "tools/assets/n64texconv/__init__.py"
    spec = importlib.util.spec_from_file_location("_ootfa_ui_v08_stock_converter", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stock_bytes(converter, png: Path, fmt: str) -> bytes:
    family = converter.G_IM_FMT_IA if fmt.startswith("ia") else converter.G_IM_FMT_I
    size = {4: converter.G_IM_SIZ_4b, 8: converter.G_IM_SIZ_8b, 16: converter.G_IM_SIZ_16b}[BITS[fmt]]
    image = converter.N64Image.from_png(str(png), family, size)
    if image is None:
        raise ValueError("Stock converter refused PNG")
    return image.to_bin(False, False)


def catalog(path: Path) -> dict:
    data = json.loads(path.read_text())
    if sha(path) != CATALOG_SHA256 or data.get("source_revision") != REVISION:
        raise ValueError("Catalog differs from the explicitly reviewed v0.8 source identity")
    return data


def source_file(tree: Path, path: str, pins: dict) -> bytes:
    """Compare actual source with the pinned upstream git blob, not HEAD alone."""
    data = (tree / path).read_bytes()
    original = subprocess.check_output(["git", "-C", str(tree), "show", f"{REVISION}:{path}"])
    if data != original:
        raise ValueError("Source differs from pinned revision: " + path)
    pins[path] = hashlib.sha256(data).hexdigest()
    return data


def target_metadata(tree: Path, entry: dict, pins: dict) -> list[dict]:
    refs = [r for r in entry["source_refs"] if r["path"].endswith(".xml")]
    if len(refs) != 1:
        raise UITextureError("asset_identity", "Expected one XML asset reference")
    ref = refs[0]
    xml = ET.fromstring(source_file(tree, ref["path"], pins))
    asset_file = ref["asset_file"]
    node = next((n for n in xml.findall("./File") if n.attrib["Name"] == asset_file), None)
    if node is None:
        raise ValueError("XML asset file missing")
    textures = {n.attrib["Name"]: n.attrib for n in node.findall("Texture")}
    symbols = [ref["symbol"]]
    if entry["id"] == "game_over.title":
        symbols = ["gGameOverP1Tex", "gGameOverP2Tex", "gGameOverP3Tex"]
    elif ref.get("related_symbols"):
        raise UITextureError("composite", "This background composition requires a separate reviewed compositor")
    folder = "place_title_cards" if entry["group"] == "place_title" else asset_file
    cpath = f"assets/textures/{folder}/{asset_file}.c"
    # Several ZAPD files generate their C into extracted rather than assets.
    if not (tree / cpath).exists():
        cpath = f"extracted/ntsc-1.0/assets/textures/{folder}/{asset_file}.c"
        cdata = (tree / cpath).read_text()
        pins[cpath] = sha(tree / cpath)
    else:
        cdata = source_file(tree, cpath, pins).decode()
    for consumer in entry["source_refs"]:
        if consumer["path"].endswith(".c"):
            source_file(tree, consumer["path"], pins)
    records = []
    for symbol in symbols:
        n = textures[symbol]
        fmt, width, height, offset = n["Format"], int(n["Width"]), int(n["Height"]), int(n["Offset"], 16)
        if fmt not in BITS:
            raise UITextureError("format", "Unsupported texture format")
        match = re.search(r"\b" + re.escape(symbol) + r"\s*\[[^;{}]*\]\s*=\s*\{\s*#include\s+\"([^\"]+)\"", cdata)
        if not match:
            raise ValueError("Cannot locate exact texture declaration/include: " + symbol)
        incpath = match.group(1)
        if not incpath.endswith(f"/{symbol}.{fmt}.inc.c"):
            raise ValueError("Texture include identity differs")
        pngpath = "extracted/ntsc-1.0/" + incpath.removesuffix(".inc.c") + ".png"
        original = tree / pngpath
        if original.is_symlink():
            raise ValueError("Pristine PNG must not be a symlink")
        with Image.open(original) as image:
            if image.size != (width, height):
                raise ValueError("Pristine PNG geometry differs from XML")
        records.append({"asset_file": asset_file, "symbol": symbol, "format": fmt,
                        "width": width, "height": height, "offset": offset,
                        "bytes": width * height * BITS[fmt] // 8, "incpath": incpath,
                        "pngpath": pngpath, "source_c": cpath, "xml_path": ref["path"],
                        "original_png_sha256": sha(original)})
    first, render = records[0], entry["render"]
    if (first["format"], first["width"], first["height"], first["offset"]) != (
            render["format"], render["width"], render["height"], int(render["segment_offset"], 16)):
        raise ValueError("Catalog and pinned XML geometry differ")
    return records


def render_label(entry: dict, targets: list[dict], font: Path) -> tuple[list[Image.Image], dict]:
    width, height = sum(t["width"] for t in targets), targets[0]["height"]
    # Navi's entire logical word needs all8rows; this is explicit, restricted to
    # that32x8 consumer, and does not remove any ink or shrink a rendered image.
    tiny = entry["id"] == "hud.navi"
    image, metrics = rasterize_text(entry["target"], (width + 2, height + 2) if tiny else (width, height),
                                    font, font_size=8 if tiny else (24 if height >= 24 else 14),
                                    min_font_size=8 if tiny else 10, padding=1)
    if tiny:
        image = image.crop((1, 1, width + 1, height + 1))
        metrics["padding"] = 0
        metrics["policy"] = "explicit-eight-pixel-font-zero-padding32x8-navi-only"
        metrics["raster_ink_bbox"] = list(image.getchannel("A").getbbox())
        metrics["baseline_y"] -= 1
    fmt = targets[0]["format"]
    alpha = image.getchannel("A")
    if fmt in {"ia4", "i4", "i8"}:
        image = Image.merge("LA", (alpha, alpha.point(lambda a: 255 if a else 0) if fmt == "ia4" else alpha))
        metrics["coverage_encoding"] = "intensity;IA4-alpha-is-one-bit" if fmt == "ia4" else "intensity"
    if entry["id"] == "game_over.title":
        # Stock uses TEXEL0 alpha for silhouette and TEXEL1's unchanged scrolling
        # mask for colour modulation. A one-pixel black outline preserves that
        # visible distinction while the complete word spans all three strips.
        silhouette = alpha.filter(ImageFilter.MaxFilter(3))
        image = Image.merge("LA", (alpha, silhouette))
        metrics["composition"] = "one-logical192x32-raster-split-horizontal64+64+64-preserved-mask"
    return split_horizontal(image, [t["width"] for t in targets]), metrics


def render_save_heading(entry: dict, targets: list[dict], font: Path, tree: Path, pins: dict):
    """Remove only SAVE ink using an exact clean donor of the same stone panel."""
    donor_name = "extracted/ntsc-1.0/assets/textures/icon_item_static/gPauseGameOver10Tex.ia8.png"
    donor_path = tree / donor_name
    if sha(donor_path) != "45fb539007b65635e8837c5fda9d51929f0db75c74dfa5a16fcd4e4d76176769":
        raise ValueError("Clean save-heading donor differs from reviewed PNG")
    with Image.open(tree / targets[0]["pngpath"]) as original_png, Image.open(donor_path) as donor_png:
        original, donor = original_png.convert("LA"), donor_png.convert("LA")
    if ImageChops.difference(original.getchannel("A"), donor.getchannel("A")).getbbox() is not None:
        raise ValueError("Save heading donor changes panel alpha")
    if ImageChops.difference(original.getchannel("L"), donor.getchannel("L")).getbbox() != (23, 4, 62, 18):
        raise ValueError("Save heading donor changes pixels outside original SAVE letters")
    image, metrics = rasterize_text(entry["target"], (78, 18), font,
                                    font_size=16, min_font_size=12, padding=1)
    alpha = image.getchannel("A")
    # Only intensity changes. Stone alpha and all other pixels remain exact.
    intensity = donor.getchannel("L")
    white_shadow = Image.new("L", donor.size)
    white_shadow.paste(alpha, (2, 3))
    black_ink = Image.new("L", donor.size)
    black_ink.paste(alpha, (1, 2))
    intensity = Image.composite(Image.new("L", donor.size, 255), intensity, white_shadow)
    intensity = Image.composite(Image.new("L", donor.size, 0), intensity, black_ink)
    result = Image.merge("LA", (intensity, donor.getchannel("A")))
    pins[donor_name] = sha(donor_path)
    metrics["composition"] = "clean-exact-stone-donor-black-ink-white-shadow-alpha-preserved"
    metrics["donor_png"] = donor_name
    metrics["donor_original_difference_bbox"] = [23, 4, 62, 18]
    metrics["raster_ink_bbox"] = list(black_ink.getbbox())
    return [result], metrics


def compile_catalog(catalog_path: Path, tree: Path, font: Path, output: Path) -> dict:
    data = catalog(catalog_path)
    if output.exists() or output.is_symlink() or not output.resolve().parent.name == "private" or not output.name.startswith("ui-v08-"):
        raise ValueError("Choose a fresh direct private/ui-v08-* output directory")
    if subprocess.check_output(["git", "-C", str(tree), "rev-parse", "HEAD"], text=True).strip() != REVISION:
        raise ValueError("Expected pinned pristine upstream tree")
    converter = stock_converter(tree)
    pins, records, reports = {}, [], []
    for name in ("include/pause.h", "include/interface.h", "include/item.h", "src/code/z_parameter.c",
                 "tools/assets/n64texconv/__init__.py", "tools/assets/n64texconv/src/libn64texconv/n64texconv.c"):
        source_file(tree, name, pins)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ui-v08-stage-", dir=output.parent) as tmp:
        stage = Path(tmp)
        for entry in data["entries"]:
            label = entry["id"]
            if entry["group"] not in GROUPS:
                reports.append({"id": label, "status": "preserved-existing-or-out-of-scope"})
                continue
            try:
                if entry["group"] == "pause_heading" and label != "pause_heading.save":
                    raise UITextureError("background_artwork", "Heading text shares stone panel tiles; safe background-preserving compositor remains")
                if label == "game_over.page_heading":
                    raise UITextureError("semantic_placeholder", "Source texture is blank stone artwork; animated GameOver title is translated separately")
                targets = target_metadata(tree, entry, pins)
                images, metrics = (render_save_heading(entry, targets, font, tree, pins)
                                   if label == "pause_heading.save" else render_label(entry, targets, font))
                compiled = []
                for target, image in zip(targets, images, strict=True):
                    packed = pack_texture(image, target["format"])
                    decoded = unpack_texture(packed, image.size, target["format"])
                    visible = decoded.getchannel("A").getbbox()
                    if visible is None:
                        raise UITextureError("quantized_empty", "Quantization removed all visible ink")
                    stem = label + ("-" + target["symbol"] if len(targets) > 1 else "")
                    png, binary = stage / f"{stem}.png", stage / f"{stem}.{target['format']}"
                    decoded.convert("RGBA").save(png)
                    binary.write_bytes(packed)
                    if pack_texture(decoded, target["format"]) != packed or stock_bytes(converter, png, target["format"]) != packed:
                        raise ValueError("Texture failed stock converter roundtrip: " + label)
                    compiled.append(dict(target, id=label, png={"path": png.name, "sha256": sha(png)},
                                         binary={"path": binary.name, "sha256": sha(binary)},
                                         encoded_ink_bbox=list(visible), stock_converter_roundtrip=True))
                records.append({"id": label, "logical": entry["target"], "metrics": metrics, "targets": compiled})
                reports.append({"id": label, "status": "generated", "font_size": metrics["font_size"], "targets": len(compiled)})
            except UITextureError as error:
                reports.append({"id": label, "status": "refused", "code": error.code, "reason": str(error), "details": error.details})
        manifest = {"format": "ootfa-ui-textures-v2", "policy": POLICY, "source_revision": REVISION,
                    "catalog_sha256": CATALOG_SHA256, "generator_sha256": sha(Path(__file__)),
                    "font_sha256": sha(font), "source_pins": pins,
                    "entries": records, "reports": reports, "rom_modified": False, "in_game_review": "unrun",
                    "summary": {"generated_labels": len(records), "generated_targets": sum(len(e["targets"]) for e in records),
                                "refused": sum(e["status"] == "refused" for e in reports),
                                "groups": dict(Counter(e["id"].split(".")[0] for e in records))}}
        save(stage / "manifest.json", manifest)
        stage.rename(output)
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = compile_catalog(args.catalog, args.source, args.font, args.output)
    print(json.dumps(manifest["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
