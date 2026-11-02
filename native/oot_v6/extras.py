"""Frozen v0.8 UI/title/Persian-name inputs and exact final-ROM readback.

This module installs only the reviewed extras into a caller-owned independent
tree. The caller owns message source edits, existing34UI, compilation, CRC and
all unrelated-DMA/relocation verification. No ROM is built or overwritten here.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys

from ootfa.rom import CODE_DMA_INDEX, extract_dma_file, read_dma_table

ROOT = Path(__file__).resolve().parents[2]
UI_DIRECTORY = ROOT / "private/ui-v08-expanded-a2"
UI_MANIFEST_SHA = "a458da4897babf55a83a50fdefdd48dcbf6f07d1ed99df188731749f0746253f"
TITLE_DIRECTORY = ROOT / "private/title-v08-ready-r2"
TITLE_MANIFEST_SHA = "6ed1039545aa12ccc7b7369bf6d657661f5c2a89e003e161954a5a12e559df12"
NAME_DIRECTORY = ROOT / "private/name-v1-atlas-20261101-final"
NAME_MANIFEST_SHA = "df5b237c36a2526ac9ed53130f3ef65a31bacf7ad1dbfbc7de301c69e30e60b5"
NAME_ATLAS_SHA = "0f10ca2225811cc9375f133b1709f66dee2a8539dddc3838a894b1e09cf49d46"
NAME_INCLUDE_SHA = "811b94db269974dc68c015dd8a92f0e59e7e1dc8961f3ac3f9b9ee96e22f5279"
NAME_HOOKS_REFERENCE = ROOT / "private/name-v1-hooks-20261101-final2/manifest.json"
NAME_HOOKS_SHA = "4bb0c7b34d5df4eeca58c7f3c8c8a6d8412506d7d1c8b6b6334635fc5ba79e5c"
ORIGINAL_SHA = "c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506"
V07_SHA = "f4190961022cbd1e07f30b54d23a7bdbaa1b0ff857225d9052aefb8a714a7713"
FORMAT = "ootfa-v6-extras-installed-v1"
RECIPE_PINS = {
    "native/ui_textures_v2/install.py": "1594303e4ecaa33e4d2fcc1cb90e62b334ed6aadb17d281c97f615be187bbb9e",
    "src/ootfa/ui_textures_v2.py": "001ec3109ca028c86af76960e40a7f620c56b53428a213e9aa32de2b0a54dfa6",
    "native/title_fa_v1/build.py": "c5f7fe99d378b53bbf5f2bda1a7261571ec08ae84f87559536886b56c34f8a7f",
    "native/oot_v3/boot_relocations.py": "c62e92220f2fbe2c00645321ab5043867f700737ed912a6b91558ffbc6bdd5a4",
    "native/persian_name_v1/prepare.py": "2471f9e60679facb491c0a99bc689eb54276860d467dbbceb186709371d733de",
    "native/persian_name_v1/core.h": "0ad75aa7840c9891b1a2903e1b2bb1f01ee491d259723a3e80bb66b9463452b3",
    "native/persian_name_v1/core.inc": "b249c60169998b9af86e65d76276941223daff82dbcf35f219aeef9b3667bf0f",
    "native/persian_name_v1/file_select.inc": "7d27953af867dfdab27fbb54cc3d79201fd15121ccbf7064bfc08aa89efb1705",
    "native/persian_name_v1/message.inc": "4e1ecdc342df0ad02f7ee79021987ae88208f7219916a2f654dad2f1873413f2",
    "native/persian_name_v1/message_adapter.py": "b3ae98f1283604d222d1d41bd4414a676a9f7abc0e66514bf4a8bec96cedc865",
    "native/persian_name_v1/generate.py": "53df527202a018e6d81adb6a56952eadedd58af49f2aeda37190311f4f4b86f5",
    "src/ootfa/player_name.py": "c1905d1d08a8b196e657202d8f8d38a4964cad097ac5bb5faef486498bd6a7a7",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_file(path: Path, expected: str) -> Path:
    if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != expected:
        raise ValueError("Pinned extras input/source hash differs: " + str(path))
    return path


def load_helper(relative: str, label: str):
    path = checked_file(ROOT / relative, RECIPE_PINS[relative])
    spec = importlib.util.spec_from_file_location("_ootfa_v6_extras_" + label, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclass annotations resolve their module.
    spec.loader.exec_module(module)
    return module


def check_frozen_inputs(plan: dict) -> None:
    if plan.get("format") != FORMAT or not plan.get("frozen_inputs"):
        raise ValueError("Missing frozen extras installation plan")
    for name, expected in plan["frozen_inputs"].items():
        checked_file(Path(name), expected)


def validate_ui_plan(rows: list[dict]) -> None:
    """Bind supplied range/path metadata back to the immutable accepted manifest."""
    checked_file(UI_DIRECTORY / "manifest.json", UI_MANIFEST_SHA)
    manifest = json.loads((UI_DIRECTORY / "manifest.json").read_text())
    expected = [target for entry in manifest["entries"] for target in entry["targets"]]
    if len(rows) != 286 or len(rows) != len(expected):
        raise ValueError("UI plan has the wrong accepted target count")
    for row, target in zip(rows, expected, strict=True):
        for key in ("id", "asset_file", "symbol", "format", "width", "height", "offset", "bytes", "incpath", "pngpath",
                    "source_c", "xml_path", "original_png_sha256", "binary", "png"):
            if row.get(key) != target[key]:
                raise ValueError("UI plan source/range/hash differs from pinned manifest: " + key)
        counterpart = {
            "binary_path": str((UI_DIRECTORY / target["binary"]["path"]).resolve()),
            "png_path": str((UI_DIRECTORY / target["png"]["path"]).resolve()),
            "target_png": target["pngpath"], "target_inc": "build/ntsc-1.0/" + target["incpath"],
            "binary_sha256": target["binary"]["sha256"], "png_sha256": target["png"]["sha256"],
        }
        if any(row.get(key) != value for key, value in counterpart.items()):
            raise ValueError("UI plan derived destination/path/hash differs from pinned manifest")


def validate_inputs(source_tree: Path) -> tuple:
    """Complete input/source validation before installing into the build tree."""
    for relative, expected in RECIPE_PINS.items():
        checked_file(ROOT / relative, expected)
    checked_file(UI_DIRECTORY / "manifest.json", UI_MANIFEST_SHA)
    checked_file(TITLE_DIRECTORY / "manifest.json", TITLE_MANIFEST_SHA)
    checked_file(NAME_DIRECTORY / "manifest.json", NAME_MANIFEST_SHA)
    checked_file(NAME_DIRECTORY / "atlas.i4", NAME_ATLAS_SHA)
    checked_file(NAME_DIRECTORY / "atlas.inc", NAME_INCLUDE_SHA)
    checked_file(NAME_HOOKS_REFERENCE, NAME_HOOKS_SHA)
    ui = load_helper("native/ui_textures_v2/install.py", "ui")
    title = load_helper("native/title_fa_v1/build.py", "title")
    name = load_helper("native/persian_name_v1/prepare.py", "name")
    manifest = title.validate_assets(source_tree, TITLE_DIRECTORY, TITLE_MANIFEST_SHA)
    atlas = json.loads((NAME_DIRECTORY / "manifest.json").read_text())
    if (atlas.get("schema"), atlas.get("format"), atlas.get("texture_count"), atlas.get("texture_bytes"), atlas.get("atlas_sha256")) != (
            "ootfa-persian-name-atlas-v1", "I4", 188, 24064, NAME_ATLAS_SHA):
        raise ValueError("Unexpected final name atlas identity/geometry")
    for relative, expected in name.SOURCE_HASHES.items():
        checked_file(source_tree / relative, expected)
    return ui, title, name, manifest


def verify_installed_names(target_tree: Path) -> list[dict]:
    checked_file(NAME_HOOKS_REFERENCE, NAME_HOOKS_SHA)
    hooks = json.loads(NAME_HOOKS_REFERENCE.read_text())
    expected = dict(hooks["outputs"])
    for filename in ("core.h", "core.inc", "message.inc", "atlas.inc"):
        source_digest = NAME_INCLUDE_SHA if filename == "atlas.inc" else RECIPE_PINS["native/persian_name_v1/" + filename]
        expected["src/code/ootfa_name/" + filename] = source_digest
    rows = []
    for relative, source_digest in sorted(expected.items()):
        checked_file(target_tree / relative, source_digest)
        rows.append({"relative": relative, "sha256": source_digest})
    return rows


def install_all(source_tree: Path, target_tree: Path, output_dir: Path) -> dict:
    """Install reviewed extras and generate fresh name hooks; do not edit messages.

    Call after creating a distinct nativev6 clone and before make. output_dir
    must be a fresh private directory, usually generated_output/'extras'. The
    returned frozen_inputs mapping is ready to merge into generated_snapshot.
    """
    source_tree, target_tree, output_dir = map(lambda p: Path(p).resolve(), (source_tree, target_tree, output_dir))
    private = (ROOT / "private").resolve()
    if (output_dir.exists() or not output_dir.is_relative_to(private) or source_tree == target_tree
            or source_tree in target_tree.parents or target_tree in source_tree.parents
            or not target_tree.is_relative_to(private / "builds")
            or any(tag in target_tree.name for tag in ("restored-", "oot-v2", "oot-v3", "oot-v4", "oot-v5"))):
        raise ValueError("Extras require a fresh private output and independent nonhistorical build tree")
    ui, title, name, title_manifest = validate_inputs(source_tree)
    ui_plan = ui.installation_plan(UI_DIRECTORY, UI_MANIFEST_SHA, target_tree)
    validate_ui_plan(ui_plan)
    if len(ui_plan) != 286 or len({row["id"] for row in ui_plan}) != 284:
        raise ValueError("Expected the accepted284-label/286-texture UI checkpoint")
    for relative, expected in name.SOURCE_HASHES.items():
        checked_file(target_tree / relative, expected)
    checked_file(target_tree / title.ACTOR, title.SOURCE_HASHES[str(title.ACTOR)])
    # Ensure no known include destination is a symlink before any target mutation.
    include_destinations = [target_tree / Path(name.CHOOSE).parent / "ootfa_name", target_tree / "src/code/ootfa_name"]
    for destination in include_destinations:
        if destination.is_symlink() or destination.exists():
            raise ValueError("Name include destination already exists; choose an untouched clone")
    output_dir.mkdir(parents=True)
    hooks_dir = output_dir / "name-hooks"
    hooks = name.install(source_tree, hooks_dir, NAME_DIRECTORY)
    reference = json.loads(NAME_HOOKS_REFERENCE.read_text())
    if hooks != reference:
        raise ValueError("Fresh name hooks differ from the frozen final2 source checkpoint")
    copied = []

    def copy_input(source: Path, relative: str, expected: str, group: str):
        checked_file(source, expected)
        target = target_tree / relative
        if target.is_symlink() or any(p.is_symlink() for p in target.parents if p.is_relative_to(target_tree)):
            raise ValueError("Copied extras destination must not be linked")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied.append({"group": group, "source": str(source), "target": str(target), "relative": relative, "sha256": expected})

    for relative, expected in hooks["outputs"].items():
        copy_input(hooks_dir / relative, relative, expected, "name-file-select")
    for filename in ("core.h", "core.inc", "message.inc", "atlas.inc"):
        source = NAME_DIRECTORY / filename if filename == "atlas.inc" else ROOT / "native/persian_name_v1" / filename
        copy_input(source, "src/code/ootfa_name/" + filename, digest(source.read_bytes()), "name-message-includes")
    ui.install(ui_plan, target_tree)
    for row in ui_plan:
        copied.append({"group": "expanded-ui", "source": row["png_path"], "target": str(target_tree / row["target_png"]),
                       "relative": row["target_png"], "sha256": row["png_sha256"]})
    title_result = title.install(source_tree, TITLE_DIRECTORY, TITLE_MANIFEST_SHA, target_tree)
    for entry in title_manifest["entries"]:
        if entry["target_png"]:
            relative = entry["target_png"]
            copied.append({"group": "title-object", "source": str(TITLE_DIRECTORY / entry["png"]),
                           "target": str(target_tree / relative), "relative": relative, "sha256": entry["png_sha256"]})
            inc = target_tree / "build/ntsc-1.0/assets/objects/object_mag" / entry["inc"]
            if inc.is_symlink():
                raise ValueError("Title converter include must not be linked")
            inc.unlink(missing_ok=True)
    for filename, relative, expected in (
        ("z_en_mag.c", str(title.ACTOR), title_manifest["source_patch_sha256"]),
        ("ootfa_title_fa_v1.inc", str(title.ACTOR.parent / "ootfa_title_fa_v1.inc"), title_manifest["runtime_include_sha256"]),
    ):
        copied.append({"group": "title-source", "source": str(TITLE_DIRECTORY / filename), "target": str(target_tree / relative),
                       "relative": relative, "sha256": expected})
    frozen = {}

    def freeze(path: Path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Frozen extras input must be a regular file: " + str(path))
        frozen[str(path.resolve())] = digest(path.read_bytes())

    for row in copied:
        for key in ("source", "target"):
            checked_file(Path(row[key]), row["sha256"])
            freeze(Path(row[key]))
    for relative in RECIPE_PINS:
        freeze(ROOT / relative)
    freeze(Path(__file__))
    for path in (UI_DIRECTORY / "manifest.json", TITLE_DIRECTORY / "manifest.json", NAME_DIRECTORY / "manifest.json",
                 NAME_DIRECTORY / "atlas.i4", NAME_DIRECTORY / "atlas.inc", NAME_HOOKS_REFERENCE, hooks_dir / "manifest.json"):
        freeze(path)
    for row in ui_plan:
        freeze(Path(row["binary_path"]))
    for entry in title_manifest["entries"]:
        for key in ("png", "binary", "inc"):
            freeze(TITLE_DIRECTORY / entry[key])
    for relative in name.SOURCE_HASHES:
        freeze(source_tree / relative)
    for relative in title.SOURCE_HASHES:
        freeze(source_tree / relative)
    affected = sorted({row["asset_file"] for row in ui_plan})
    plan = {"format": FORMAT, "source_tree": str(source_tree), "target_tree": str(target_tree), "output_dir": str(output_dir),
            "manifests": {"ui": UI_MANIFEST_SHA, "title": TITLE_MANIFEST_SHA, "name_atlas": NAME_MANIFEST_SHA,
                          "name_hooks": NAME_HOOKS_SHA}, "ui_plan": ui_plan, "title_install": title_result,
            "copied_files": copied, "frozen_inputs": frozen,
            "asset_segments": affected + ["object_mag"], "exact_elf_segments": ["ovl_file_choose", "ovl_En_Mag", "code"],
            "source_message_edits": "caller-owned;not-edited-by-extras", "existing34_ui": "caller-owned;not-selected-by-extras",
            "rom_readback": "unrun", "emulator": "unrun"}
    check_frozen_inputs(plan)
    (output_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    return plan


def dma_index(linker: str, dma: list, segment: str) -> int:
    if re.fullmatch(r"[A-Za-z0-9_]+", segment) is None:
        raise ValueError("Unexpected DMA segment name")
    values = re.findall(r"0x([0-9a-fA-F]+)\s+_" + re.escape(segment) + r"SegmentRomStart(?:\s|$)", linker)
    starts = {int(value, 16) for value in values}
    if len(starts) != 1:
        raise ValueError("Segment must have one unique linker VROM start: " + segment)
    matches = [i for i, entry in enumerate(dma) if entry.vrom_start == next(iter(starts)) and not entry.is_syms]
    if len(matches) != 1:
        raise ValueError("Segment must map to one concrete DMA file: " + segment)
    return matches[0]


def require_exact_section(reader, segment: str, actual: bytes) -> dict:
    """Use the emitted new ELF section's ENTIRE bytes, with no masks/exemptions."""
    section = ".." + segment
    if section not in reader.by_name or reader.by_name[section][1] == 8:
        raise ValueError("Missing emitted ROM ELF section: " + section)
    expected = reader.data(section)
    if expected != actual:
        raise ValueError("Entire new ELF section differs from actual ROM DMA: " + section)
    return {"section": section, "bytes": len(actual), "sha256": digest(actual), "entire_emitted_section": "passed"}


def atlas_occurrences(payload: bytes, atlas: bytes, expected_count: int) -> list[int]:
    offsets, position = [], 0
    while True:
        position = payload.find(atlas, position)
        if position < 0:
            break
        offsets.append(position)
        position += 1
    if len(offsets) != expected_count or any(offset % 8 for offset in offsets):
        raise ValueError("Name atlas occurrence count/alignment differs from compiled source contract")
    return offsets


def verify_all(final_rom, original_rom, v07_rom, target_tree: Path, plan: dict) -> dict:
    """Verify exact changed assets/sections; return only individually proved DMA indices."""
    target_tree = Path(target_tree).resolve()
    if str(target_tree) != plan.get("target_tree"):
        raise ValueError("Extras plan belongs to another target tree")
    if plan.get("manifests") != {"ui": UI_MANIFEST_SHA, "title": TITLE_MANIFEST_SHA, "name_atlas": NAME_MANIFEST_SHA,
                                  "name_hooks": NAME_HOOKS_SHA}:
        raise ValueError("Extras plan manifest checkpoints differ")
    check_frozen_inputs(plan)
    validate_ui_plan(plan["ui_plan"])
    name_sources = verify_installed_names(target_tree)
    ui, title, _, _ = validate_inputs(Path(plan["source_tree"]))
    def read(value):
        return value if isinstance(value, bytes) else Path(value).read_bytes()
    actual, original, previous = map(read, (final_rom, original_rom, v07_rom))
    if digest(original) != ORIGINAL_SHA or digest(previous) != V07_SHA:
        raise ValueError("Original/v0.7 ROM identity differs from immutable checkpoints")
    dma, old_dma, previous_dma = map(read_dma_table, (actual, original, previous))
    if not len(dma) == len(old_dma) == len(previous_dma):
        raise ValueError("Extras changed DMA table count")
    linker = (target_tree / "build/ntsc-1.0/oot-ntsc-1.0.map").read_text()
    ui_actual, ui_previous, indices = {}, {}, {}
    for name in sorted({row["asset_file"] for row in plan["ui_plan"]}):
        index = dma_index(linker, dma, name)
        if old_dma[index].is_syms or previous_dma[index].is_syms:
            raise ValueError("UI DMA file kind differs")
        indices[name] = index
        ui_actual[name] = extract_dma_file(actual, dma[index])
        ui_previous[name] = extract_dma_file(previous, previous_dma[index])
    ui_report = ui.verify_segments(ui_actual, ui_previous, plan["ui_plan"])
    # Verify normal make actually converted every changed UI PNG to exact bytes.
    for row in plan["ui_plan"]:
        if title.inc_bytes(target_tree / row["target_inc"]) != Path(row["binary_path"]).read_bytes():
            raise ValueError("Built UI converter bytes differ: " + row["symbol"])
    title.verify(Path(plan["source_tree"]), TITLE_DIRECTORY, TITLE_MANIFEST_SHA, target_tree)
    object_index = dma_index(linker, dma, "object_mag")
    indices["object_mag"] = object_index
    object_report = title.verify_object_payload(extract_dma_file(actual, dma[object_index]),
        extract_dma_file(original, old_dma[object_index]), TITLE_DIRECTORY, TITLE_MANIFEST_SHA, Path(plan["source_tree"]))
    relocations = load_helper("native/oot_v3/boot_relocations.py", "relocations")
    verifier = relocations.RelocationVerifier(Path(plan["source_tree"]), target_tree)
    section_reports = []
    atlas = checked_file(NAME_DIRECTORY / "atlas.i4", NAME_ATLAS_SHA).read_bytes()
    try:
        for segment in ("ovl_file_choose", "ovl_En_Mag", "code"):
            index = dma_index(linker, dma, segment)
            if segment == "code" and index != CODE_DMA_INDEX:
                raise ValueError("Code linker segment maps to unexpected DMA index")
            indices[segment] = index
            payload = extract_dma_file(actual, dma[index])
            row = dict(require_exact_section(verifier.new, segment, payload), dma_index=index)
            if segment == "ovl_En_Mag":
                row["title_runtime_textures"] = title.verify_overlay_payload(payload, TITLE_DIRECTORY, TITLE_MANIFEST_SHA,
                                                                              Path(plan["source_tree"]))
            elif segment in {"ovl_file_choose", "code"}:
                row["exact_name_atlas_offsets"] = atlas_occurrences(payload, atlas, 2 if segment == "ovl_file_choose" else 1)
                row["name_atlas_sha256"] = NAME_ATLAS_SHA
            section_reports.append(row)
    finally:
        verifier.close()
    if len(set(indices.values())) != len(indices):
        raise ValueError("Different extras segments alias one DMA index")
    reasons = []
    for segment, index in sorted(indices.items(), key=lambda row: row[1]):
        proof = ("exact-selected-UI-and-all-unselected-bytes-vs-v07" if segment in ui_actual else
                 "exact-selected-title-textures-and-all-unselected-object-bytes-vs-original" if segment == "object_mag" else
                 "entire-new-emitted-ELF-section-byte-for-byte")
        reasons.append({"dma_index": index, "segment": segment, "proof": proof})
    return {"format": "ootfa-v6-extras-rom-readback-v1", "final_rom_sha256": digest(actual),
            "ui": ui_report, "title_object": object_report, "entire_elf_sections": section_reports,
            "installed_name_sources": name_sources,
            "justified_changed_dma_indices": sorted(indices.values()), "changed_dma_justifications": reasons,
            "frozen_input_count": len(plan["frozen_inputs"]), "frozen_inputs": "passed",
            "unrelated_dma": "caller-must-prove-identical-or-exact-relocations",
            "existing34_ui_and_message_streams": "caller-owned-verification", "emulator": "unrun-by-extras"}
