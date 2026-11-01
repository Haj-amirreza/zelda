#!/usr/bin/env python3
"""Validate/apply Persian UI v2 assets to an already cloned independent tree.

No build tree is created here and no ROM is overwritten. The caller owns the
combined build, immutable historical checkpoints and full DMA/relocation audit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from PIL import Image

from ootfa.ui_textures_v2 import (CATALOG_SHA256, POLICY, REVISION, catalog,
                                 pack_texture, sha, stock_bytes, stock_converter)

ROOT = Path(__file__).resolve().parents[2]


def checked_file(directory: Path, metadata: dict) -> Path:
    name = metadata["path"]
    if not isinstance(name, str) or Path(name).name != name:
        raise ValueError("Generated asset must be a simple filename")
    path = directory / name
    if path.is_symlink() or not path.is_file() or sha(path) != metadata["sha256"]:
        raise ValueError("Generated asset absent, linked or hash changed: " + name)
    return path


def installation_plan(directory: Path, manifest_sha256: str, target_tree: Path,
                      catalog_path: Path = ROOT / "translations/fa/ui-labels.json") -> list[dict]:
    if sha(directory / "manifest.json") != manifest_sha256:
        raise ValueError("Explicit manifest checkpoint hash differs")
    manifest = json.loads((directory / "manifest.json").read_text())
    if (manifest.get("format"), manifest.get("policy"), manifest.get("source_revision"), manifest.get("catalog_sha256")) != (
            "ootfa-ui-textures-v2", POLICY, REVISION, CATALOG_SHA256):
        raise ValueError("Unexpected UI v2 manifest identity")
    if manifest["generator_sha256"] != sha(ROOT / "src/ootfa/ui_textures_v2.py"):
        raise ValueError("Generated manifest belongs to a different compiler source checkpoint")
    entries = {entry["id"]: entry for entry in catalog(catalog_path)["entries"]}
    report_ids = [r["id"] for r in manifest["reports"] if r["status"] == "generated"]
    if report_ids != [e["id"] for e in manifest["entries"]] or len(set(report_ids)) != len(report_ids):
        raise ValueError("Manifest must contain exactly the generated labels")
    converter = stock_converter(target_tree)
    plan, seen, spans = [], set(), {}
    for row in manifest["entries"]:
        entry = entries[row["id"]]
        if entry["target"] != row["logical"] or entry["group"] in {"file_select", "options", "name_entry"}:
            raise ValueError("Logical catalog text or immutable existing labels differ")
        ref = next(r for r in entry["source_refs"] if r["path"].endswith(".xml"))
        symbols = [ref["symbol"]] if entry["id"] != "game_over.title" else ["gGameOverP1Tex", "gGameOverP2Tex", "gGameOverP3Tex"]
        if [t["symbol"] for t in row["targets"]] != symbols:
            raise ValueError("Unexpected composite texture symbols")
        for texture in row["targets"]:
            from xml.etree import ElementTree as ET
            xmlpath, cpath = texture["xml_path"], texture["source_c"]
            if texture["asset_file"] != ref["asset_file"] or xmlpath != ref["path"]:
                raise ValueError("Texture asset identity differs from catalog")
            for name in (xmlpath, cpath):
                if sha(target_tree / name) != manifest["source_pins"][name]:
                    raise ValueError("Target asset source differs from pinned source: " + name)
            xml = ET.fromstring((target_tree / xmlpath).read_bytes())
            asset = next(n for n in xml.findall("./File") if n.attrib["Name"] == texture["asset_file"])
            node = next(n.attrib for n in asset.findall("Texture") if n.attrib["Name"] == texture["symbol"])
            expected = (node["Format"], int(node["Width"]), int(node["Height"]), int(node["Offset"], 16))
            actual = tuple(texture[k] for k in ("format", "width", "height", "offset"))
            if expected != actual or texture["symbol"] in seen:
                raise ValueError("Texture dimensions/offset differ or duplicate target")
            seen.add(texture["symbol"])
            incpath = texture["incpath"]
            if not re.fullmatch(r"assets/textures/[A-Za-z0-9_]+/" + re.escape(texture["symbol"]) + r"\." + texture["format"] + r"\.inc\.c", incpath):
                raise ValueError("Unsafe or mismatching include path")
            pngpath = "extracted/ntsc-1.0/" + incpath.removesuffix(".inc.c") + ".png"
            if pngpath != texture["pngpath"]:
                raise ValueError("Target PNG is not converter include counterpart")
            original = target_tree / pngpath
            if original.is_symlink() or sha(original) != texture["original_png_sha256"]:
                raise ValueError("Target PNG no longer pristine: " + texture["symbol"])
            png, binary = checked_file(directory, texture["png"]), checked_file(directory, texture["binary"])
            with Image.open(png) as image:
                if image.size != (texture["width"], texture["height"]) or pack_texture(image, texture["format"]) != binary.read_bytes():
                    raise ValueError("PNG does not reproduce packed texture")
            if binary.stat().st_size != texture["bytes"] or stock_bytes(converter, png, texture["format"]) != binary.read_bytes():
                raise ValueError("Stock converter or packed byte count differs")
            start, stop = texture["offset"], texture["offset"] + texture["bytes"]
            if any(start < end and begin < stop for begin, end in spans.setdefault(texture["asset_file"], [])):
                raise ValueError("Overlapping UI target spans")
            spans[texture["asset_file"]].append((start, stop))
            plan.append(dict(texture, png_path=str(png.resolve()), binary_path=str(binary.resolve()),
                             binary_sha256=texture["binary"]["sha256"], png_sha256=texture["png"]["sha256"],
                             target_png=pngpath, target_inc="build/ntsc-1.0/" + incpath))
    if len(plan) != manifest["summary"]["generated_targets"]:
        raise ValueError("Generated texture count differs")
    return plan


def install(plan: list[dict], target_tree: Path) -> None:
    """Apply only a fully validated plan, removing exactly stale converter output."""
    protected = [ROOT / "private/builds/restored-20261030/zelda-oot-reference",
                 ROOT / "private/builds/oot-v5-sample-20261101"]
    if target_tree.resolve() in [p.resolve() for p in protected]:
        raise ValueError("Cannot apply UI assets to an immutable reference/historical build")
    # Validate all inputs first, so a known mismatched asset causes no mutation.
    for row in plan:
        destination = target_tree / row["target_png"]
        if destination.is_symlink() or sha(destination) != row["original_png_sha256"]:
            raise ValueError("Target texture changed since planning: " + row["symbol"])
        if sha(Path(row["png_path"])) != row["png_sha256"]:
            raise ValueError("Generated PNG changed since planning")
        if (target_tree / row["target_inc"]).is_symlink():
            raise ValueError("Generated include must not be linked")
    for row in plan:
        shutil.copyfile(row["png_path"], target_tree / row["target_png"])
        generated = target_tree / row["target_inc"]
        generated.unlink(missing_ok=True)


def verify_segments(actual_by_asset: dict[str, bytes], previous_by_asset: dict[str, bytes],
                    plan: list[dict]) -> dict:
    """Read every target byte and require all other bytes in each affected DMA.

    Both maps contain decompressed DMA bytes from the *actual ROMs*, keyed by the
    asset_file names in the manifest. Full unrelated-DMA/relocation checks remain
    the combined builder's responsibility.
    """
    results = []
    names = set(row["asset_file"] for row in plan)
    for asset in sorted(names):
        actual, previous = actual_by_asset[asset], previous_by_asset[asset]
        if len(actual) != len(previous):
            raise ValueError("UI DMA size changed: " + asset)
        restored = bytearray(actual)
        used = set()
        for row in (r for r in plan if r["asset_file"] == asset):
            start, end = row["offset"], row["offset"] + row["bytes"]
            if start < 0 or end > len(actual) or used.intersection(range(start, end)):
                raise ValueError("UI readback range overlaps/exceeds DMA")
            used.update(range(start, end))
            expected = Path(row["binary_path"]).read_bytes()
            if hashlib.sha256(expected).hexdigest() != row["binary_sha256"] or actual[start:end] != expected:
                raise ValueError("Actual ROM UI bytes differ: " + row["id"] + "/" + row["symbol"])
            restored[start:end] = previous[start:end]
            results.append({"id": row["id"], "asset_file": asset, "symbol": row["symbol"],
                            "offset": start, "bytes": len(expected), "sha256": row["binary_sha256"], "status": "passed"})
        if bytes(restored) != previous:
            raise ValueError("Unselected bytes changed within UI DMA: " + asset)
    return {"format": "ootfa-ui-v2-rom-readback", "targets": results, "affected_dma_files": sorted(names),
            "target_bytes": "passed", "all_unselected_bytes_in_affected_dma": "passed"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    plan = installation_plan(args.directory, args.manifest_sha256, args.target)
    if args.apply:
        install(plan, args.target)
    print(json.dumps({"targets": len(plan), "affected_assets": sorted(set(t["asset_file"] for t in plan)),
                      "applied": args.apply}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
