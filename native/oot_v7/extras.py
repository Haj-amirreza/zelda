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
import struct
import sys

from ootfa.rom import CODE_DMA_INDEX, FONT_DMA_INDEX, extract_dma_file, read_dma_table

ROOT = Path(__file__).resolve().parents[2]
UI_DIRECTORY = ROOT / "private/ui-v08-expanded-a2"
UI_MANIFEST_SHA = "a458da4897babf55a83a50fdefdd48dcbf6f07d1ed99df188731749f0746253f"
TITLE_DIRECTORY = ROOT / "private/title-v08-fontless-v2-a2"
TITLE_MANIFEST_SHA = "9f66f81d0e85726fe102935fd45c657f194946bad6c295614736d594eb62fd06"
NAME_DIRECTORY = ROOT / "private/name-v2-atlas-20261103-a1"
NAME_MANIFEST_SHA = "8961dca397083398eb15d002e60db26142340f8d40c34b50369b9f2112321578"
NAME_ATLAS_SHA = "0f10ca2225811cc9375f133b1709f66dee2a8539dddc3838a894b1e09cf49d46"
NAME_FILES = {
    "metadata.inc": "562e0310ff31b29d05736490602327ea8fdccb609c5e1d58b35272d94b65c3df",
    "file_atlas.inc": "9493cfabe7562288a1d17ee099374cb212d94e7ac4816fcaf48f3b49889ad9f2",
    "font_append.inc": "20a74270072aab9ef66ce6e2f102ec1780faf5a3c996f6906aab0f142b9e4a39",
    "atlas.i4": "0f10ca2225811cc9375f133b1709f66dee2a8539dddc3838a894b1e09cf49d46",
}
FONT_PREFIX_BYTES = 0x4580
FONT_PREFIX_SHA = "2b84863bec464eafae7220c663d9f9897503e173f79ed1090ff89147670e88b5"
FONT_ATLAS_BYTES = 24064
FONT_BANK_BYTES = FONT_PREFIX_BYTES + FONT_ATLAS_BYTES
FONT_SOURCE = Path("extracted/ntsc-1.0/assets/textures/nes_font_static/nes_font_static.c")
FONT_SOURCE_SHA = "3999cad36ca0116c96b8211d96f06709349abbd9e1a00bc12b2818b58fbd5bdd"
FONT_PATCHED_SOURCE_SHA = "bf4f09d406e33d40590c5a58947ad8796ebcda46dbe1e3d5beee726c3c588fa5"
FONT_BANK_SHA = "62db7b7da07f02307fa5ec0ea3a6fe265ebebe2db03fd514067d82fe9e837177"
NAME_HOOKS_REFERENCE = ROOT / "private/name-v2-hooks-20261103-a1/manifest.json"
NAME_HOOKS_SHA = "dea994356e9d4ab025c0f82b641b4f34e57d3ad55c3caa6f5c7041efd1414589"
ORIGINAL_SHA = "c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506"
V07_SHA = "f4190961022cbd1e07f30b54d23a7bdbaa1b0ff857225d9052aefb8a714a7713"
FORMAT = "ootfa-v7-cluster-extras-installed-v1"
RECIPE_PINS = {
    "native/ui_textures_v2/install.py": "1594303e4ecaa33e4d2fcc1cb90e62b334ed6aadb17d281c97f615be187bbb9e",
    "src/ootfa/ui_textures_v2.py": "001ec3109ca028c86af76960e40a7f620c56b53428a213e9aa32de2b0a54dfa6",
    "native/title_fa_v1/build.py": "c5f7fe99d378b53bbf5f2bda1a7261571ec08ae84f87559536886b56c34f8a7f",
    "native/title_fa_v2/build.py": "fea36104542677a8fd66d7759a31905a211d9177d3b67862dedcd0d2bc6d7674",
    "native/oot_v3/boot_relocations.py": "c62e92220f2fbe2c00645321ab5043867f700737ed912a6b91558ffbc6bdd5a4",
    "native/persian_name_v2/prepare.py": "497f579500098167b6cf3b647d1f1c2cb325315817c44c056b1fc25896514570",
    "native/persian_name_v2/core.h": "f6ce815fd36093d37b7857187430ed841ebfb6ab9dff148c0273eb38701fa765",
    "native/persian_name_v2/core.inc": "ce6123154559cd20eb378f02e9a70beb527dda81cc626b7272917ac792930896",
    "native/persian_name_v2/file_select.inc": "6339fa4efecad0801827a822f7ebae27128f0714a37c58a0bc942e91c3bf785c",
    "native/persian_name_v2/message.inc": "e7ede80214b6a0d2aa6b71afb63d9270ca459ffe7d0fcb5945a1891c0f676e27",
    "native/persian_name_v2/message_adapter.py": "b4bf2437f1bc32cbdc7021bbec7878ca708df57d4b577a7790743a95f62f19ef",
    "native/persian_name_v2/generate.py": "20facda6b0dce3994d638b4c9b7c0f249111b8bfa902a03778e9b7a631d37254",
    "native/persian_name_v2/font_bank.py": "f442ea41d2695ffd5b3792b6eaca86f2fd477cfa108a9d43b66acc0eea632afe",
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
    spec = importlib.util.spec_from_file_location("_ootfa_v6a2_extras_" + label, path)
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
    for filename, expected in NAME_FILES.items():
        checked_file(NAME_DIRECTORY / filename, expected)
    checked_file(NAME_HOOKS_REFERENCE, NAME_HOOKS_SHA)
    ui = load_helper("native/ui_textures_v2/install.py", "ui")
    title = load_helper("native/title_fa_v2/build.py", "title")
    name = load_helper("native/persian_name_v2/prepare.py", "name")
    manifest = title.validate_assets(source_tree, TITLE_DIRECTORY, TITLE_MANIFEST_SHA)
    atlas = json.loads((NAME_DIRECTORY / "manifest.json").read_text())
    if (atlas.get("schema"), atlas.get("texture_count"), atlas.get("texture_bytes"), atlas.get("atlas_sha256"),
            atlas.get("stock_prefix_bytes"), atlas.get("dma_atlas_offset"), atlas.get("new_zero_padding_bytes"),
            atlas.get("new_font_bank_bytes"), atlas.get("resident_main_pixel_bytes"), atlas.get("file_select_pixel_definitions")) != (
            "ootfa-persian-name-atlas-v2", 188, FONT_ATLAS_BYTES, NAME_ATLAS_SHA,
            FONT_PREFIX_BYTES, FONT_PREFIX_BYTES, 0, FONT_BANK_BYTES, 0, 1):
        raise ValueError("Unexpected final name atlas identity/geometry")
    if atlas.get("files") != NAME_FILES:
        raise ValueError("Name-v2 metadata/sidecar identities differ")
    checked_file(source_tree / FONT_SOURCE, FONT_SOURCE_SHA)
    font = load_helper("native/persian_name_v2/font_bank.py", "font")
    font.validate(source_tree, NAME_DIRECTORY)
    for relative, expected in name.SOURCE_HASHES.items():
        checked_file(source_tree / relative, expected)
    return ui, title, name, manifest


def verify_installed_title_sources(target_tree: Path, title, manifest: dict) -> list[dict]:
    expected = {str(title.ACTOR): manifest["source_patch_sha256"],
                str(title.HEADER): manifest["header_patch_sha256"],
                str(title.ACTOR.parent / "ootfa_title_fa_v1.inc"): manifest["runtime_include_sha256"]}
    # These global types and stock loader remain the pinned retail ABI.
    expected.update({relative: value for relative, value in title.SOURCE_HASHES.items()
                     if relative.startswith("include/") or relative in {"src/code/z_kanfont.c", "src/n64dd/z_n64dd.c"}})
    rows = []
    for relative, expected_sha in sorted(expected.items()):
        checked_file(target_tree / relative, expected_sha)
        rows.append({"relative": relative, "sha256": expected_sha})
    return rows


def verify_installed_names(target_tree: Path) -> list[dict]:
    checked_file(NAME_HOOKS_REFERENCE, NAME_HOOKS_SHA)
    hooks = json.loads(NAME_HOOKS_REFERENCE.read_text())
    expected = dict(hooks["outputs"])
    for filename in ("core.h", "core.inc", "message.inc", "metadata.inc"):
        source_digest = NAME_FILES[filename] if filename == "metadata.inc" else RECIPE_PINS["native/persian_name_v2/" + filename]
        expected["src/code/ootfa_name/" + filename] = source_digest
    expected[str(FONT_SOURCE)] = FONT_PATCHED_SOURCE_SHA
    expected[str(FONT_SOURCE.parent / "ootfa_name_font_append.inc")] = NAME_FILES["font_append.inc"]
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
            or not target_tree.name.startswith("oot-v6a2-cluster-v7-")
            or any(tag in target_tree.name for tag in ("restored-", "oot-v2", "oot-v3", "oot-v4", "oot-v5"))):
        raise ValueError("Extras require a fresh private output and independent nonhistorical build tree")
    ui, title, name, title_manifest = validate_inputs(source_tree)
    ui_plan = ui.installation_plan(UI_DIRECTORY, UI_MANIFEST_SHA, target_tree)
    validate_ui_plan(ui_plan)
    if len(ui_plan) != 286 or len({row["id"] for row in ui_plan}) != 284:
        raise ValueError("Expected the accepted284-label/286-texture UI checkpoint")
    for relative, expected in name.SOURCE_HASHES.items():
        checked_file(target_tree / relative, expected)
    checked_file(target_tree / FONT_SOURCE, FONT_SOURCE_SHA)
    for relative, expected in title.SOURCE_HASHES.items():
        checked_file(target_tree / relative, expected)
    # Ensure no known include destination is a symlink before any target mutation.
    include_destinations = [target_tree / Path(name.CHOOSE).parent / "ootfa_name", target_tree / "src/code/ootfa_name"]
    for destination in include_destinations:
        if destination.is_symlink() or destination.exists():
            raise ValueError("Name include destination already exists; choose an untouched clone")
    font_appendix = target_tree / FONT_SOURCE.parent / "ootfa_name_font_append.inc"
    if font_appendix.exists() or font_appendix.is_symlink():
        raise ValueError("Name font appendix already exists; choose an untouched clone")
    output_dir.mkdir(parents=True)
    hooks_dir = output_dir / "name-hooks"
    hooks = name.install(source_tree, hooks_dir, NAME_DIRECTORY)
    reference = json.loads(NAME_HOOKS_REFERENCE.read_text())
    if hooks != reference:
        raise ValueError("Fresh name hooks differ from the frozen v2-a1 source checkpoint")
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
    for filename in ("core.h", "core.inc", "message.inc", "metadata.inc"):
        source = NAME_DIRECTORY / filename if filename == "metadata.inc" else ROOT / "native/persian_name_v2" / filename
        copy_input(source, "src/code/ootfa_name/" + filename, digest(source.read_bytes()), "name-message-includes")
    font = load_helper("native/persian_name_v2/font_bank.py", "font")
    font_dir = output_dir / "font-bank"
    font_result = font.install(source_tree, target_tree, NAME_DIRECTORY, font_dir)
    validate_font_plan(font_result)
    for filename, relative, expected in (
        ("nes_font_static.c", str(FONT_SOURCE), font_result["patched_source_sha256"]),
        ("ootfa_name_font_append.inc", str(FONT_SOURCE.parent / "ootfa_name_font_append.inc"), NAME_FILES["font_append.inc"]),
    ):
        copied.append({"group": "name-font-bank", "source": str(font_dir / filename), "target": str(target_tree / relative),
                       "relative": relative, "sha256": expected})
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
        ("z_en_mag.h", str(title.HEADER), title_manifest["header_patch_sha256"]),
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
                 *[NAME_DIRECTORY / filename for filename in NAME_FILES], NAME_HOOKS_REFERENCE, hooks_dir / "manifest.json"):
        freeze(path)
    for filename in ("manifest.json", "expected-font-bank.bin"):
        freeze(font_dir / filename)
    freeze(source_tree / FONT_SOURCE)
    freeze(source_tree / "spec/spec")
    for row in ui_plan:
        freeze(Path(row["binary_path"]))
    for entry in title_manifest["entries"]:
        for key in ("png", "binary", "inc"):
            freeze(TITLE_DIRECTORY / entry[key])
    for relative in name.SOURCE_HASHES:
        freeze(source_tree / relative)
    for relative in title.SOURCE_HASHES:
        freeze(source_tree / relative)
        freeze(target_tree / relative)
    freeze(TITLE_DIRECTORY / "layout_probe.c")
    affected = sorted({row["asset_file"] for row in ui_plan})
    plan = {"format": FORMAT, "source_tree": str(source_tree), "target_tree": str(target_tree), "output_dir": str(output_dir),
            "manifests": {"ui": UI_MANIFEST_SHA, "title": TITLE_MANIFEST_SHA, "name_atlas": NAME_MANIFEST_SHA,
                          "name_hooks": NAME_HOOKS_SHA}, "ui_plan": ui_plan, "title_install": title_result, "font_install": font_result,
            "copied_files": copied, "frozen_inputs": frozen,
            "asset_segments": affected + ["object_mag", "nes_font_static"], "exact_elf_segments": ["ovl_file_choose", "ovl_En_Mag", "code"],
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


def title_profile_offset(reader) -> int:
    """Resolve the actual ActorProfile object from the emitted ELF symbol table."""
    section_name = "..ovl_En_Mag"
    if section_name not in reader.by_name:
        raise ValueError("Missing title ELF section")
    section = reader.by_name[section_name]
    found = []
    for table_index, table in enumerate(reader.sections):
        if table[1] != 2:
            continue
        if table[9] != 16 or table[5] % 16:
            raise ValueError("Invalid title ELF symbol table")
        for index in range(table[5] // 16):
            name, value, identity = reader.symbol(table_index, index)
            if name != "En_Mag_Profile":
                continue
            raw = struct.unpack(">IIIBBH", reader.read(table[4] + index * 16, 16))
            offset = value - section[3]
            if (identity[3] != section_name or raw[2] != 0x20 or raw[3] != 0x11
                    or offset < 0 or offset % 4 or offset + 0x20 > section[5]):
                raise ValueError("Title ActorProfile ELF symbol size/section/range differs")
            found.append(offset)
    if len(found) != 1:
        raise ValueError("Expected one ELF-resolved En_Mag_Profile")
    return found[0]


def verify_title_profile(new_reader, old_reader, payload: bytes, title) -> dict:
    offset, old_offset = title_profile_offset(new_reader), title_profile_offset(old_reader)
    old_payload = old_reader.data("..ovl_En_Mag")
    prefix = old_payload[old_offset:old_offset + 12]
    if len(prefix) != 12 or payload[offset:offset + 12] != prefix:
        raise ValueError("Title ActorProfile actor/category/flags/object prefix changed")
    report = title.verify_profile_payload(payload, offset)
    report.update({"offset_source": "unique-emitted-ELF-global-object-symbol",
                   "original_profile_offset": old_offset, "original_profile_prefix_sha256": digest(prefix),
                   "profile_prefix_unchanged": True})
    return report


def atlas_occurrences(payload: bytes, atlas: bytes, expected_count: int) -> list[int]:
    if not atlas or expected_count < 0:
        raise ValueError("Expected nonempty name atlas and nonnegative occurrence count")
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


def validate_font_plan(report: dict) -> None:
    expected = {"source_relative": str(FONT_SOURCE), "pristine_source_sha256": FONT_SOURCE_SHA,
                "patched_source_sha256": FONT_PATCHED_SOURCE_SHA,
                "font_dma_index": FONT_DMA_INDEX, "required_final_font_uncompressed": True,
                "stock_prefix_bytes": FONT_PREFIX_BYTES, "stock_prefix_sha256": FONT_PREFIX_SHA,
                "new_zero_padding_bytes": 0, "atlas_offset": FONT_PREFIX_BYTES, "atlas_bytes": FONT_ATLAS_BYTES,
                "atlas_sha256": NAME_ATLAS_SHA, "expected_bank_bytes": FONT_BANK_BYTES,
                "expected_bank_sha256": FONT_BANK_SHA, "stock_prefix_preserved": True, "spec_changed": False,
                "appendix_sha256": NAME_FILES["font_append.inc"]}
    if any(report.get(key) != value for key, value in expected.items()):
        raise ValueError("Font plan prefix/tail/range/uncompressed contract differs")


def verify_font_dma(rom: bytes, entry, original: bytes, previous: bytes, atlas: bytes) -> dict:
    """Prove exact prefix+tail in physically uncompressed final DMA21 bytes."""
    if (entry.is_syms or entry.rom_end != 0 or entry.is_compressed or entry.size != FONT_BANK_BYTES
            or entry.rom_start < 0 or entry.rom_start + entry.size > len(rom)):
        raise ValueError("Lazy-DMA NES font must be an exact-size uncompressed physical ROM bank")
    if (len(original) != FONT_PREFIX_BYTES or digest(original) != FONT_PREFIX_SHA or previous != original
            or len(atlas) != FONT_ATLAS_BYTES or digest(atlas) != NAME_ATLAS_SHA):
        raise ValueError("Original/v0.7 font prefix or appended atlas identity differs")
    payload = extract_dma_file(rom, entry)
    physical = rom[entry.rom_start:entry.rom_start + entry.size]
    if (payload != physical or payload[:FONT_PREFIX_BYTES] != original or payload[FONT_PREFIX_BYTES:] != atlas
            or digest(payload) != FONT_BANK_SHA):
        raise ValueError("Final font physical prefix/tail/offset bytes differ")
    return {"font_dma_index": FONT_DMA_INDEX, "uncompressed": True, "rom_end": entry.rom_end,
            "physical_rom_start": entry.rom_start, "physical_byte_count": len(physical),
            "physical_and_extracted_bytes_identical": True, "stock_prefix_bytes": FONT_PREFIX_BYTES,
            "stock_prefix_sha256": FONT_PREFIX_SHA, "prefix_equal_original_and_v07": True,
            "atlas_offset": FONT_PREFIX_BYTES, "atlas_bytes": len(atlas), "atlas_sha256": NAME_ATLAS_SHA,
            "bank_sha256": FONT_BANK_SHA, "zero_padding_bytes": 0,
            "all188_cells_byte_exact": all(payload[FONT_PREFIX_BYTES+i*128:FONT_PREFIX_BYTES+(i+1)*128] ==
                                           atlas[i*128:(i+1)*128] for i in range(188))}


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
    validate_font_plan(plan["font_install"])
    name_sources = verify_installed_names(target_tree)
    ui, title, _, title_manifest = validate_inputs(Path(plan["source_tree"]))
    title_sources = verify_installed_title_sources(target_tree, title, title_manifest)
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
    font_index = dma_index(linker, dma, "nes_font_static")
    if font_index != FONT_DMA_INDEX:
        raise ValueError("NES font linker segment maps to unexpected DMA index")
    font_report = verify_font_dma(actual, dma[font_index], extract_dma_file(original, old_dma[font_index]),
        extract_dma_file(previous, previous_dma[font_index]), checked_file(NAME_DIRECTORY / "atlas.i4", NAME_ATLAS_SHA).read_bytes())
    font_backend = load_helper("native/persian_name_v2/font_bank.py", "font")
    font_report["backend_verifier"] = font_backend.verify_rom(actual, NAME_DIRECTORY)
    indices["nes_font_static"] = font_index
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
        if title.base.inc_bytes(target_tree / row["target_inc"]) != Path(row["binary_path"]).read_bytes():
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
                row["title_actor_profile"] = verify_title_profile(verifier.new, verifier.old, payload, title)
            elif segment in {"ovl_file_choose", "code"}:
                row["exact_name_atlas_offsets"] = atlas_occurrences(payload, atlas, 1 if segment == "ovl_file_choose" else 0)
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
                 "uncompressed-DMA21-original17792-byte-prefix-plus-exact24064-byte-atlas-at0x4580-no-padding" if segment == "nes_font_static" else
                 "entire-new-emitted-ELF-section-byte-for-byte")
        reasons.append({"dma_index": index, "segment": segment, "proof": proof})
    return {"format": "ootfa-v6a2-extras-rom-readback-v2", "final_rom_sha256": digest(actual),
            "ui": ui_report, "title_object": object_report, "entire_elf_sections": section_reports,
            "name_font_bank": font_report,
            "installed_name_sources": name_sources,
            "installed_title_sources": title_sources,
            "justified_changed_dma_indices": sorted(indices.values()), "changed_dma_justifications": reasons,
            "frozen_input_count": len(plan["frozen_inputs"]), "frozen_inputs": "passed",
            "unrelated_dma": "caller-must-prove-identical-or-exact-relocations",
            "existing34_ui_and_message_streams": "caller-owned-verification", "emulator": "unrun-by-extras"}
