#!/usr/bin/env python3
"""Emit a version-checked, native N64 source overlay for a limited text proof.

The input decompilation tree is read-only. Outputs belong in an ignored build
directory, then can be copied onto a separate build tree. No ROM is emitted by
this helper and no game text/assets are copied into this source directory.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
from pathlib import Path
import shutil

from ootfa.font import compile_font
from ootfa.layout import compile_layout
from ootfa.messages import CONTROLS
from ootfa.rom import extract_english_messages


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXPECTED_MESSAGE_SHA256 = "3fa1499928a708a90981aeeffc923eaf339bb36fd022ebb4e5ea8a286fecc161"
UNSUPPORTED = {0x0F, 0x10, 0x13, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F}


def source_page_starts(raw: bytes) -> list[int]:
    """Follow the stock decoder's raw starts, including delayed-break args."""
    starts = [0]
    offset = 0
    while offset < len(raw):
        byte = raw[offset]
        offset += 1
        if byte in UNSUPPORTED or byte >= 0x9F:
            raise ValueError("Proof message has dynamic text, choices, background, or an icon")
        if byte in CONTROLS:
            _, count = CONTROLS[byte]
            if offset + count > len(raw):
                raise ValueError("Truncated source control")
            offset += count
            if byte in {0x04, 0x0C}:
                starts.append(offset)
            if byte == 0x02:
                return starts
    raise ValueError("Source message has no END")


def edit_source(source: str) -> str:
    def replace_once(old: str, new: str) -> None:
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"Expected one pinned source anchor: {old[:70]!r}")
        source = source.replace(old, new, 1)

    replace_once('#include "assets/textures/parameter_static/parameter_static.h"',
                 '#include "assets/textures/parameter_static/parameter_static.h"\n\n#include "ootfa_data.inc"')
    replace_once('    s16 y = msgCtx->textPosY;\n    STACK_PAD(s32);\n',
                 '    s16 y = msgCtx->textPosY;\n    STACK_PAD(s32);\n\n'
                 '    if (sOotfaSuppressStock) {\n        return;\n    }\n')
    replace_once('void Message_DrawText(PlayState* play, Gfx** gfxP) {',
                 'static void Ootfa_Message_DrawTextStock(PlayState* play, Gfx** gfxP) {')
    replace_once('void Message_LoadItemIcon(PlayState* play, u16 itemId, s16 y) {',
                 '#include "ootfa_draw.inc"\n\nvoid Message_LoadItemIcon(PlayState* play, u16 itemId, s16 y) {')
    replace_once('    msgCtx->textDelayTimer = 0;\n    msgCtx->textUnskippable = msgCtx->textDelay = msgCtx->textDelayTimer = 0;',
                 '    Ootfa_SelectPage(play);\n    msgCtx->textDelayTimer = 0;\n'
                 '    msgCtx->textUnskippable = msgCtx->textDelay = msgCtx->textDelayTimer = 0;')
    replace_once('    s16 textBoxType;\n\n    // clang-format off',
                 '    s16 textBoxType;\n\n    sOotfaCurrentPage = NULL;\n\n    // clang-format off')
    return source


def prepare(source_tree: Path, rom: Path, output: Path) -> dict:
    source_path = source_tree / "src/code/z_message.c"
    source_bytes = source_path.read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != EXPECTED_MESSAGE_SHA256:
        raise ValueError("z_message.c differs from the inspected pinned upstream revision; refusing blind patch")
    definitions = json.loads((HERE / "proof-pages.json").read_text(encoding="utf-8"))
    raw_messages = {entry["id"]: bytes.fromhex(entry["data_hex"])
                    for entry in extract_english_messages(rom.read_bytes())}
    output.mkdir(parents=True, exist_ok=True)
    lines = [line for entry in definitions["messages"] for page in entry["pages"] for line in page]
    font = compile_font(ROOT / "assets/fonts/Vazirmatn-Regular.ttf", output / "font", lines)
    atlas = (output / "font/glyphs.i4").read_bytes()
    content = ['/* Original generated Persian proof data; no source dialogue. */',
               'typedef u8 uint8_t;', 'typedef u16 uint16_t;', 'typedef s16 int16_t;',
               '#include "ootfa_renderer.h"', '#include "ootfa_renderer_impl.inc"',
               'typedef struct {', '    u16 textId;', '    u16 sourceStart;',
               '    OotfaLayout layout;', '    u16 lineCount;', '} OotfaGamePage;',
               'static const u64 sOotfaAtlas[] = {']
    for start in range(0, len(atlas), 32):
        content.append('    ' + ', '.join('0x' + atlas[i:i+8].hex() + 'ULL'
                                        for i in range(start, min(start + 32, len(atlas)), 8)) + ',')
    content.append('};')
    pages = []
    for entry in definitions["messages"]:
        text_id = entry["id"]
        raw = raw_messages[text_id]
        starts = source_page_starts(raw)
        if len(starts) != len(entry["pages"]):
            raise ValueError(f"{text_id}: translation/source page count mismatch")
        for page_index, (page, source_start) in enumerate(zip(entry["pages"], starts)):
            if not 1 <= len(page) <= 3:
                raise ValueError("Proof pages must have one to three short lines")
            layout = compile_layout(font, page, output / f"page-{text_id}-{page_index}", width=240, line_height=16)
            name = f"sOotfaGlyphs_{text_id[2:]}_{page_index}"
            content.append(f'static const OotfaGlyph {name}[] = {{')
            for record in layout["glyphs"]:
                content.append('    {%d, %d, %d, %d},' % tuple(record[key] for key in
                               ("glyph_index", "x", "y", "reveal_order")))
            content.append('};')
            pages.append({"id": text_id, "page": page_index, "source_start": source_start,
                          "source_sha256": hashlib.sha256(raw).hexdigest(),
                          "name": name, "glyph_count": len(layout["glyphs"]),
                          "cluster_count": layout["cluster_count"], "line_count": len(page)})
    content.append('static const OotfaGamePage sOotfaPages[] = {')
    for page in pages:
        content.append('    {%s, %d, {%s, %d, %d}, %d},' %
                       (page["id"], page["source_start"], page["name"], page["glyph_count"],
                        page["cluster_count"], page["line_count"]))
    content.extend(['};', 'static const OotfaGamePage* sOotfaCurrentPage = NULL;',
                    'static s32 sOotfaSuppressStock = false;', ''])
    (output / "ootfa_data.inc").write_text('\n'.join(content), encoding="ascii")
    shutil.copyfile(ROOT / "native/ootfa_renderer.h", output / "ootfa_renderer.h")
    shutil.copyfile(ROOT / "native/ootfa_renderer.c", output / "ootfa_renderer_impl.inc")
    shutil.copyfile(HERE / "ootfa_draw.inc", output / "ootfa_draw.inc")
    source = source_bytes.decode("utf-8")
    patched = edit_source(source)
    (output / "z_message.c").write_text(patched, encoding="utf-8")
    (output / "z_message.patch").write_text(''.join(difflib.unified_diff(
        source.splitlines(True), patched.splitlines(True),
        fromfile="a/src/code/z_message.c", tofile="b/src/code/z_message.c")), encoding="utf-8")
    result = {"status": "generated-native-proof-not-built-or-emulator-validated",
              "source_sha256": EXPECTED_MESSAGE_SHA256, "message_count": len(definitions["messages"]),
              "page_count": len(pages), "atlas_bytes": len(atlas), "font_glyph_count": font["glyph_count"],
              "pages": pages}
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + '\n', encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.source, args.rom, args.output)
    print(json.dumps({key: value for key, value in result.items() if key != "pages"}, indent=2))


if __name__ == "__main__":
    main()
