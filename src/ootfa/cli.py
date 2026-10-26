"""Command-line authoring tools. No command claims to build a Persian ROM."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from .bps import create_patch, apply_patch
from .font import compile_font
from .layout import compile_layout
from .messages import export_catalog
from .rom import inspect_rom, extract_english_messages, normalize_rom
from .text import visual_line
from .translation import TRANSLATION_FORMAT, translation_stats, merge_translations

PAL_11_SHA1 = "cfbb98d392e4a9d39da8285d10cbef3974c2f012"


def write_new(path: Path, data: bytes) -> None:
    """Never overwrite ROMs or existing user files, even on a path alias."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OoT Persian authoring toolkit (not yet an integrated game patch)")
    sub = p.add_subparsers(dest="command", required=True)
    inspect = sub.add_parser("inspect", help="Identify ROM byte order, version and hashes")
    inspect.add_argument("rom", type=Path)
    norm = sub.add_parser("normalize", help="Write a separate big-endian z64 image")
    norm.add_argument("rom", type=Path)
    norm.add_argument("output", type=Path)
    extract = sub.add_parser("extract", help="Extract raw English message records (USA NTSC 1.0 only; not ROM-tested yet)")
    extract.add_argument("rom", type=Path)
    extract.add_argument("output", type=Path)
    catalog = sub.add_parser("catalog", help="Extract a lossless structured translation catalog (USA NTSC 1.0)")
    catalog.add_argument("rom", type=Path)
    catalog.add_argument("output", type=Path)
    check = sub.add_parser("translation-check", help="Validate version-bound draft files and report honest coverage")
    check.add_argument("catalog", type=Path)
    check.add_argument("translations", type=Path, nargs="+")
    check.add_argument("--merge-output", type=Path, help="Optional private output including original game text")
    shape = sub.add_parser("shape", help="Show shaped visual storage order for a plain line")
    shape.add_argument("text")
    font = sub.add_parser("font", help="Compile Vazirmatn I4 atlas, preview and portable C layout")
    font.add_argument("--font", type=Path, required=True)
    font.add_argument("--samples", type=Path, required=True)
    font.add_argument("--output", type=Path, required=True)
    font.add_argument("--width", type=int, default=256)
    for name, help_text in (("bps-create", "Make a BPS diff from two existing files"),
                            ("bps-apply", "Apply an existing BPS patch with CRC validation")):
        patch = sub.add_parser(name, help=help_text)
        patch.add_argument("source", type=Path)
        patch.add_argument("target" if name == "bps-create" else "patch", type=Path)
        patch.add_argument("output", type=Path)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "inspect":
            result = inspect_rom(args.rom.read_bytes())
            result["matches_arabic_patch_base_pal_1_1"] = result["sha1"] == PAL_11_SHA1
            print(json.dumps(result, indent=2))
        elif args.command == "normalize":
            write_new(args.output, normalize_rom(args.rom.read_bytes()))
        elif args.command == "extract":
            messages = extract_english_messages(args.rom.read_bytes())
            catalog = {"format": "ootfa-raw-messages-v1", "source": inspect_rom(args.rom.read_bytes()),
                       "status": "untranslated", "messages": messages}
            write_new(args.output, (json.dumps(catalog, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            print(f"Extracted {len(messages)} raw records; preserve control codes and ordered-font special entries.")
        elif args.command == "catalog":
            catalog = export_catalog(extract_english_messages(args.rom.read_bytes()))
            catalog["source"] = inspect_rom(args.rom.read_bytes())
            write_new(args.output, (json.dumps(catalog, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            print(f"Extracted {len(catalog['entries'])} structured records; no translations filled automatically.")
        elif args.command == "translation-check":
            catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
            combined = {"format": TRANSLATION_FORMAT, "entries": []}
            for filename in args.translations:
                batch = json.loads(filename.read_text(encoding="utf-8"))
                if batch.get("format") != TRANSLATION_FORMAT or not isinstance(batch.get("entries"), list):
                    raise ValueError(f"Invalid translation file: {filename.name}")
                combined["entries"].extend(batch["entries"])
            stats = translation_stats(catalog, combined)
            if args.merge_output is not None:
                merged = merge_translations(catalog, combined)
                write_new(args.merge_output, (json.dumps(merged, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            print(json.dumps(stats, indent=2))
        elif args.command == "shape":
            print(visual_line(args.text))
        elif args.command == "font":
            lines = json.loads(args.samples.read_text(encoding="utf-8"))["lines"]
            if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
                raise ValueError("Samples must contain a list of plain strings under lines")
            if args.output.exists():
                raise ValueError("Choose a new output directory; existing artifacts are not overwritten")
            if len(lines) > 32 or any(len(line) > 1024 for line in lines):
                raise ValueError("Samples exceed the authoring page limit")
            if not 1 <= args.width <= 1024:
                raise ValueError("Width must be between 1 and 1024 pixels")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".ootfa-", dir=args.output.parent) as temporary:
                staged = Path(temporary) / "font"
                metadata = compile_font(args.font, staged, lines)
                layout = compile_layout(metadata, lines, staged, args.width)
                staged.rename(args.output)
            print(f"Built {metadata['glyph_count']} glyphs at {metadata['pixel_size']}px, {len(layout['glyphs'])} layout records.")
            print("Authoring assets only: no ROM modified, native game adapter still required.")
        elif args.command == "bps-create":
            write_new(args.output, create_patch(args.source.read_bytes(), args.target.read_bytes()))
        elif args.command == "bps-apply":
            write_new(args.output, apply_patch(args.source.read_bytes(), args.patch.read_bytes()))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"ootfa: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
