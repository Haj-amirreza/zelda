#!/usr/bin/env python3
"""Reconstructed RAQM adapter over the unchanged, checksum-pinned v2 builder.

New source (2026-10-28), not recovery of the lost original adapter. Its input
manifest must identify the reconstructed generator and all 34 retained logical
labels. All output paths are distinct from both historical UI checkpoints.
Default CLI stage is read-only planning; actual ROM work is a separate task.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image, __version__ as PILLOW_VERSION, features

from ootfa import ui_font, ui_font_raqm
from ootfa.text import normalize_persian


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE_PATH = ROOT / "native/ui_adapter/build.py"
BASE_SHA = "4dbe9d6292d76f29a1a60440d1a4232b1cd3ec8d178d1f3f93dd3b8731e02959"
ORIGINAL_ADAPTER_SHA256 = "2a83378c8b9e083f7eab6b9580ec615ef8663a45a95a7828f055c00a06016253"
TEXTURES = ROOT / "private/ui-font/simple-labels-raqm-reconstructed-v1"
CATALOG = ROOT / "translations/fa/ui-labels.json"
MANIFEST_SHA: str | None = None
if hashlib.sha256(BASE_PATH.read_bytes()).hexdigest() != BASE_SHA:
    raise ValueError("The shared UI builder differs from the immutable 29-label implementation")
_spec = importlib.util.spec_from_file_location("ootfa_reconstructed_raqm_shared_builder", BASE_PATH)
core = importlib.util.module_from_spec(_spec)
# Load the reviewed .py directly; do not execute any preserved orphan bytecode.
exec(compile(BASE_PATH.read_bytes(), str(BASE_PATH), "exec"), core.__dict__)
_base_snapshot, _base_make = core.snapshot, core.make
TARGET = ROOT / "private/builds/oot-v2-ui-raqm-reconstructed"
RECORD = ROOT / "private/ootfa-v2-ui-raqm-reconstructed-build.json"
ROM = ROOT / "private/ootfa-v2-ui-raqm-reconstructed.z64"
READBACK = ROOT / "private/ootfa-v2-ui-raqm-reconstructed-readback.json"
PROTECTED_ROMS = dict(core.PROTECTED_ROMS)
PROTECTED_ROMS.update({
    "private/ootfa-v2-ui.z64": "355761875460d8ea59c2fd1d43f8b64e596e93e6d3fc31dfbeb46fea0d07dec6",
    "private/ootfa-v2-ui-raqm.z64": "eea271f074a79b2ab5901d4ce6790fd0d542224f827538b58795ae3bd10df126",
})


def validate_logical_entries(manifest: dict, catalog: dict) -> int:
    """Refuse missing marks, transformed input or changed catalog identities."""
    sources = {entry["id"]: entry for entry in catalog["entries"]}
    marked = 0
    for entry in manifest["entries"]:
        label, text, metrics = entry["id"], entry["logical"], entry["metrics"]
        source = sources.get(label)
        if (source is None or text != source["target"] or
                entry["logical_sha256"] != hashlib.sha256(text.encode("utf-8")).hexdigest()):
            raise ValueError("RAQM logical text differs from its original catalog: " + label)
        ui_font.validate_entry(source)
        if metrics.get("logical") != normalize_persian(text):
            raise ValueError("RAQM logical metrics differ from unchanged input: " + label)
        logical = normalize_persian(text)
        if any(0xFB50 <= ord(char) <= 0xFDFF or 0xFE70 <= ord(char) <= 0xFEFF for char in logical):
            raise ValueError("Expected logical RAQM input without presentation forms: " + label)
        marks = [{"logical_index": index, "unicode": f"U+{ord(char):04X}"}
                 for index, char in enumerate(logical) if unicodedata.combining(char)]
        if metrics.get("combining_marks") != marks:
            raise ValueError("RAQM logical mark metadata differs from unchanged input: " + label)
        expected = ("logical_text_to_raqm", "rtl", "fa", False, False, False)
        actual = tuple(metrics.get(key) for key in ("layout_method", "direction", "language",
                                                    "manual_shaping", "manual_bidi", "rescaled"))
        if actual != expected:
            raise ValueError("Expected unchanged logical RTL/Farsi RAQM shaping: " + label)
        if metrics.get("capabilities") != manifest["renderer"]["capabilities"]:
            raise ValueError("Per-label RAQM feature metadata differs: " + label)
        marked += bool(marks)
    return marked


def renderer_manifest(directory: Path) -> dict:
    path = directory / "manifest.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("RAQM manifest must be a regular, unlinked input file")
    if MANIFEST_SHA is not None and core.sha(path) != MANIFEST_SHA:
        raise ValueError("RAQM manifest differs from the explicit selected checkpoint")
    manifest = json.loads(path.read_text())
    if (manifest.get("format"), manifest.get("policy"), manifest.get("base_asset_policy"),
            manifest.get("source_revision")) != (
            "ootfa-ui-textures-v1", ui_font_raqm.POLICY_VERSION, ui_font.POLICY_VERSION, core.REVISION):
        raise ValueError("Expected the version-bound 34-label RAQM manifest")
    if len(manifest.get("entries", [])) != 34 or {entry["id"] for entry in manifest["entries"]} != set(ui_font._SIMPLE):
        raise ValueError("Expected exactly the 34 reviewed RAQM label identities")
    generator = manifest.get("generator", {})
    if (generator.get("module"), generator.get("sha256"), generator.get("shared_ui_font_sha256")) != (
            "ootfa.ui_font_raqm", core.sha(Path(ui_font_raqm.__file__)), core.sha(Path(ui_font.__file__))):
        raise ValueError("RAQM renderer/shared source hashes differ from the generated input")
    if manifest.get("catalog_sha256") != core.sha(CATALOG):
        raise ValueError("RAQM logical UI catalog changed since texture generation")
    if (manifest.get("font_sha256") != ui_font.FONT_SHA256 or
            core.sha(ROOT / "assets/fonts/Vazirmatn-Regular.ttf") != ui_font.FONT_SHA256):
        raise ValueError("RAQM source font hash differs from the generated input")
    renderer = manifest.get("renderer", {})
    actual = tuple(renderer.get(key) for key in ("pillow", "freetype", "layout_engine", "layout_method",
                                                "direction", "language", "manual_shaping", "manual_bidi"))
    expected = (PILLOW_VERSION, features.version_module("freetype2"), "RAQM", "logical_text_to_raqm",
                "rtl", "fa", False, False)
    if actual != expected or renderer.get("capabilities") != ui_font_raqm.require_raqm():
        raise ValueError("RAQM renderer feature/version metadata differs from this environment")
    if validate_logical_entries(manifest, json.loads(CATALOG.read_text())) != 5:
        raise ValueError("Expected exactly five labels retaining logical combining marks")
    return manifest


def installation_plan(directory: Path, manifest_sha: str, inventory: dict) -> list[dict]:
    if not re.fullmatch(r"[0-9a-f]{64}", manifest_sha) or core.sha(directory / "manifest.json") != manifest_sha:
        raise ValueError("RAQM build requires the explicit selected manifest SHA256")
    manifest = renderer_manifest(directory)
    report_path = core.checked_file(directory, "fit-report.json", manifest["fit_report_sha256"])
    report = json.loads(report_path.read_text())
    if (report.get("format"), report.get("policy"), report.get("catalog_sha256"), report.get("renderer")) != (
            "ootfa-ui-fit-report-v1", manifest["policy"], manifest["catalog_sha256"], manifest["renderer"]):
        raise ValueError("RAQM manifest and fit report identity/renderer differ")
    generated = [entry["id"] for entry in report["entries"] if entry["status"] == "generated"]
    if (len(generated) != 34 or len(set(generated)) != 34 or generated != [entry["id"] for entry in manifest["entries"]]
            or report.get("summary") != manifest.get("summary") or manifest["summary"]["generated"] != 34):
        raise ValueError("RAQM manifest must contain exactly the 34 successful fit-report labels")
    originals = {entry["symbol"]: entry for entry in inventory["entries"]}
    plan, symbols = [], set()
    for entry in manifest["entries"]:
        label, render = entry["id"], entry["render"]
        refs = [ref for ref in entry["source_refs"] if ref["path"].endswith(".xml")]
        if (len(refs) != 1 or refs[0]["path"] != inventory["xml_path"] or
                refs[0].get("asset_file") != "title_static" or refs[0].get("related_symbols")):
            raise ValueError("RAQM label must reference one title_static XML texture: " + label)
        symbol = refs[0]["symbol"]
        original = originals.get(symbol)
        identity = (symbol, render["width"], render["height"], render["format"])
        if original is None or ui_font._SIMPLE.get(label) != identity or symbol in symbols:
            raise ValueError("Unknown, duplicate, or unreviewed RAQM text asset: " + label)
        symbols.add(symbol)
        if (original["width"], original["height"], original["format"]) != identity[1:]:
            raise ValueError("RAQM texture geometry differs from original: " + label)
        if render["format"] not in {"ia8", "ia16"} or entry["png"].get("decoded_from_binary") is not True:
            raise ValueError("Expected decoded RAQM IA8/IA16 PNG: " + label)
        binary = core.checked_file(directory, entry["binary"]["path"], entry["binary"]["sha256"])
        png = core.checked_file(directory, entry["png"]["path"], entry["png"]["sha256"])
        length = render["width"] * render["height"] * (2 if render["format"] == "ia16" else 1)
        if binary.stat().st_size != length or entry["binary"]["bytes"] != length:
            raise ValueError("RAQM IA texture byte count differs: " + label)
        with Image.open(png) as image:
            if image.format != "PNG" or image.size != (render["width"], render["height"]):
                raise ValueError("RAQM PNG dimensions differ: " + label)
            encoded = ui_font.pack_ia8(image) if render["format"] == "ia8" else ui_font.pack_ia16(image)
        if encoded != binary.read_bytes():
            raise ValueError("RAQM PNG differs from exported IA bytes: " + label)
        plan.append({"id": label, "symbol": symbol, "format": render["format"],
                     "width": render["width"], "height": render["height"], "offset": original["offset"],
                     "bytes": length, "original_png_sha256": original["png_sha256"],
                     "png_path": str(png), "png_sha256": entry["png"]["sha256"],
                     "binary_path": str(binary), "binary_sha256": entry["binary"]["sha256"],
                     "target_png": original["png_path"]})
    return plan


def snapshot(directory: Path) -> dict:
    result = _base_snapshot(directory)
    renderer_manifest(directory)
    for path in (Path(__file__), Path(ui_font_raqm.__file__), CATALOG, ROOT / "assets/fonts/Vazirmatn-Regular.ttf"):
        result["input_files"][str(path.resolve())] = core.sha(path)
    return result


def make(compress: bool, _unused_old_log: Path) -> None:
    log = ROOT / ("private/ootfa-v2-ui-raqm-reconstructed-compress.log" if compress
                  else "private/ootfa-v2-ui-raqm-reconstructed-build.log")
    _base_make(compress, log)


# Mutate this adapter's private module object, never the original v2 source or a
# process-global imported builder. Its clone/install/verify implementation stays pinned.
core.TARGET, core.RECORD, core.ROM, core.READBACK = TARGET, RECORD, ROM, READBACK
core.PROTECTED_ROMS = PROTECTED_ROMS
core.installation_plan, core.snapshot, core.make = installation_plan, snapshot, make


def run(stage: str) -> dict:
    if stage not in {"plan", "all", "prepare", "build", "verify"}:
        raise ValueError("Unknown RAQM build stage")
    if MANIFEST_SHA is None:
        raise ValueError("An explicit selected manifest hash is required")
    if stage == "plan":
        inventory = json.loads(core.ASSETS.read_text())
        plan = installation_plan(TEXTURES.resolve(), MANIFEST_SHA, inventory)
        return {"status": "validated-plan-no-rom-modified", "labels": len(plan),
                "manifest_sha256": MANIFEST_SHA, "target": str(TARGET),
                "adapter_provenance": "reconstructed-source-2026-10-28"}
    result = core.run(stage, TEXTURES, MANIFEST_SHA)
    record = json.loads(RECORD.read_text())
    record.update({"ui_variant": "34-safe-labels-logical-raqm-reconstructed",
                   "adapter_provenance": "reconstructed-source-2026-10-28",
                   "adapter_sha256": core.sha(Path(__file__)),
                   "unrecovered_original_adapter_sha256": ORIGINAL_ADAPTER_SHA256})
    core.save(RECORD, record)
    return {**result, "adapter_provenance": record["adapter_provenance"]}


def main() -> None:
    global TEXTURES, MANIFEST_SHA
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("plan", "all", "prepare", "build", "verify"), default="plan")
    parser.add_argument("--textures", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--source", type=Path, help="Explicit supported-v2 tree; validated by the shared builder")
    args = parser.parse_args()
    TEXTURES, MANIFEST_SHA = args.textures, args.manifest_sha256
    if args.source is not None:
        core.SOURCE = args.source.resolve()
    print(json.dumps(run(args.stage), indent=2))


if __name__ == "__main__":
    main()
