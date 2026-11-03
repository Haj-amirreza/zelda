"""Read-only stock font/UI regional comparison for the PAL adapter proposal."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET

from ootfa.rom import read_dma_table
from pal_catalog import ROOT, TREE, digest, segment, symbol, US_ROM_SHA256


def xml_by_group(tree, version, group):
    config = (tree / f"baseroms/{version}/config.yml").read_text()
    pattern = r"^- name:\s*" + re.escape(group) + r"\s*\n(?:  [^\n]+\n)*?  xml_path:\s*([^\s]+)"
    match = re.search(pattern, config, re.M)
    if not match:
        # A group's implicit XML path is its group path under assets/xml.
        return tree / ("assets/xml/" + group + ".xml")
    return tree / match[1]


def xml_geometry(path):
    return {e.attrib["Name"]: {"kind": e.tag, **{k: e.attrib.get(k) for k in ("Format", "Width", "Height", "Count", "Offset")}}
            for e in ET.parse(path).getroot().iter() if e.tag in {"Texture", "Array"}}


def audit(evidence):
    us_tree = ROOT / "private/builds/restored-20261030/zelda-oot-reference"
    us_rom = (ROOT / "private/base-us-10.z64").read_bytes()
    if digest(us_rom) != US_ROM_SHA256:
        raise ValueError("US font comparison needs the pinned original")
    us_linker = (us_tree / "build/ntsc-1.0/oot-ntsc-1.0.map").read_text()
    us_config = (us_tree / "baseroms/ntsc-1.0/config.yml").read_text()
    us_offset = int(re.search(r"^dmadata_start:\s*(0x[0-9a-fA-F]+)", us_config, re.M)[1], 16)
    us_dma = read_dma_table(us_rom, us_offset)
    us_font, _ = segment(us_rom, us_dma, us_linker, "nes_font_static")
    us_code, _ = segment(us_rom, us_dma, us_linker, "code")
    pal_profile = json.loads((evidence / "profile.json").read_text())
    pal_linker = (TREE / "build/pal-1.1/oot-pal-1.1.map").read_text()
    pal_rom = (ROOT / "private/base-pal-11.z64").read_bytes()
    pal_dma = read_dma_table(pal_rom, pal_profile["dma_table_offset"])
    pal_font, _ = segment(pal_rom, pal_dma, pal_linker, "nes_font_static")
    pal_metrics = json.loads((evidence / "stock-font-metrics.json").read_text())
    width_offset = symbol(us_linker, "sFontWidths") - symbol(us_linker, "_codeSegmentStart")
    us_widths = struct.unpack_from(">144f", us_code, width_offset)
    changes = [i for i in range(len(pal_font) // 128) if pal_font[i * 128:(i + 1) * 128] != us_font[i * 128:(i + 1) * 128]]
    report = {"format": "ootfa-pal11-regional-font-ui-audit-v1", "ROM_modified": False,
        "stock_font": {"PAL_sha256": digest(pal_font), "US_sha256": digest(us_font),
                       "changed_cell_indices": changes, "ASCII_cells_0_to_94_identical": not any(i < 95 for i in changes),
                       "ASCII_widths_identical": list(us_widths[:95]) == pal_metrics["widths"][:95],
                       "changed_width_indices": [i for i, (a, b) in enumerate(zip(us_widths, pal_metrics["widths"])) if a != b]},
        "UI": [], "language_guard": "ENG0 only; GER1/FRA2 and original banks/parallel pointers retain their paths",
        "scope": "Symbol geometry comparison is not a PAL texture installation/readback or gameplay test"}
    for group in ("textures/title_static", "textures/do_action_static", "overlays/ovl_file_choose"):
        old_path = xml_by_group(us_tree, "ntsc-1.0", group)
        new_path = xml_by_group(TREE, "pal-1.1", group)
        old, new = xml_geometry(old_path), xml_geometry(new_path)
        common = old.keys() & new.keys()
        report["UI"].append({"group": group, "US_XML": str(old_path.relative_to(us_tree)),
            "PAL_XML": str(new_path.relative_to(TREE)), "US_symbols": len(old), "PAL_symbols": len(new),
            "common_symbols": len(common), "common_symbols_changed": [
                {"name": name, "US": old[name], "PAL": new[name]} for name in sorted(common) if old[name] != new[name]],
            "US_only_symbols": sorted(old.keys() - new.keys()), "PAL_only_symbols": sorted(new.keys() - old.keys())})
    (evidence / "regional-differences.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if not args.evidence.resolve().is_relative_to(ROOT / "private"):
        parser.error("Regional audit output belongs under private/")
    report = audit(args.evidence)
    print(json.dumps({"stock_font": report["stock_font"], "UI": [
        {key: item[key] for key in ("group", "US_symbols", "PAL_symbols", "common_symbols")}
        for item in report["UI"]]}, indent=2))


if __name__ == "__main__":
    main()
