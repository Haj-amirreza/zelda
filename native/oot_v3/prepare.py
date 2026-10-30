#!/usr/bin/env python3
"""Generate the version-bound native escaped-stream source patch (private output).

Reconstruction with new provenance, not exact recovery.
Reads the pinned pristine tree; optionally installs generated files in a separate
v3 tree. Original ROM, atlas, extracted dialogue and patched game source stay in
ignored build directories. The v1 and pristine trees are never modified.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import difflib
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

from ootfa.messages import encode_message
from ootfa.stream_v3 import compile_font_for_stream, compile_stream, decode_stream, encode_stream, verify_escape_unused

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from name_metrics import derive_name_metrics, i4_bounds, NAME_CHARACTERS
MESSAGE_SHA = "3fa1499928a708a90981aeeffc923eaf339bb36fd022ebb4e5ea8a286fecc161"
EXTRACTED_SHA = "bb5a6b6beb471669a55e59306c698daf6780f073a5a402f16af5109b468f95ed"
EXTRACTED_PATH = Path("extracted/ntsc-1.0/text/message_data.h")


def _protect_destination(destination: Path, source_tree: Path) -> None:
    resolved = destination.resolve()
    protected = {source_tree.resolve(), Path("/tmp/zelda-oot-reference").resolve(),
                 Path("/tmp/zelda-oot-persian").resolve(),
                 (ROOT / "private/builds/oot-v2-ui").resolve(),
                 (ROOT / "private/builds/oot-v2-ui-raqm").resolve()}
    if any(resolved == tree or tree in resolved.parents for tree in protected):
        raise ValueError("Refusing to write within the pristine or v1 source tree")


def _checked(path: Path, digest: str) -> str:
    if path.is_symlink():
        raise ValueError(f'Refusing a symlink for a pinned source file: {path}')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Pinned source hash mismatch: {path}")
    return data.decode("utf-8")


def edit_source(source: str) -> str:
    def once(old: str, new: str) -> None:
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"Expected one pinned source anchor: {old[:90]!r}")
        source = source.replace(old, new, 1)

    once("u16 Message_DrawItemIcon(PlayState* play, u16 itemId, Gfx** p, u16 i) {",
         '#include "ootfa_v3_data.inc"\n#include "ootfa_v3_runtime.inc"\n\n'
         "u16 Message_DrawItemIcon(PlayState* play, u16 itemId, Gfx** p, u16 i) {")
    # Reconstructed v3: decoded positioned icons consume one stock cache cell.
    # These anchors deliberately target only the English draw routine.
    start = source.index("void Message_DrawText(PlayState* play, Gfx** gfxP) {")
    end = source.index("void Message_LoadItemIcon(", start)
    draw = source[start:end]
    draw = draw.replace("    Gfx* gfx = *gfxP;", "    Gfx* gfx = *gfxP;\n    s32 ootfaDrawResult;", 1)
    draw = draw.replace("        character = MSG_BUF_DECODED[i];\n",
        "        character = MSG_BUF_DECODED[i];\n"
        "        ootfaDrawResult = OotfaV3_DrawPosition(play, i, charTexIdx, &gfx);\n"
        "        if (ootfaDrawResult != 0) {\n"
        "            if (ootfaDrawResult == 2) {\n"
        "                charTexIdx += FONT_CHAR_TEX_SIZE;\n"
        "            }\n"
        "            continue;\n"
        "        }\n", 1)
    scan_start = draw.index("                    for (j = i;; j++) {")
    scan_end = draw.index("                    i = j - 1;", scan_start)
    stock_scan = draw[scan_start:scan_end]
    draw = (draw[:scan_start] + "                    if (sOotfaV3Active) {\n"
            "                        j = OotfaV3_QuicktextEnd(msgCtx, i);\n"
            "                    } else {\n" + "".join("    " + line for line in stock_scan.splitlines(True)) +
            "                    }\n" + draw[scan_end:])
    source = source[:start] + draw + source[end:]
    once("    s16 decodedBufPos = 0;", "    s32 ootfaEscape;\n    s16 decodedBufPos = 0;")
    once("    msgCtx->textDelayTimer = 0;\n    msgCtx->textUnskippable = msgCtx->textDelay = msgCtx->textDelayTimer = 0;",
         "    OotfaV3_BeginDecode(play);\n    msgCtx->textDelayTimer = 0;\n"
         "    msgCtx->textUnskippable = msgCtx->textDelay = msgCtx->textDelayTimer = 0;")
    once("        // English text for NTSC, eng/ger/fra text for PAL\n        for (;;) {\n",
         "        // English text for NTSC, eng/ger/fra text for PAL\n        for (;;) {\n"
         "            if (!OotfaV3_CheckDecode(msgCtx, decodedBufPos, charTexIdx)) {\n"
         "                OotfaV3_AbortDecode(msgCtx, decodedBufPos);\n"
         "                break;\n"
         "            }\n"
         "            if (sOotfaV3Active && MSG_BUF[msgCtx->msgBufPos] == 0x03) {\n"
         "                ootfaEscape = OotfaV3_DecodeEscape(msgCtx, decodedBufPos, charTexIdx);\n"
         "                if (ootfaEscape < 0) {\n"
         "                    OotfaV3_AbortDecode(msgCtx, decodedBufPos);\n"
         "                    break;\n"
         "                }\n"
         "                if (ootfaEscape == 3) {\n"
        "                    charTexIdx += FONT_CHAR_TEX_SIZE;\n"
        "                }\n"
        "                if (ootfaEscape == 1 || ootfaEscape == 3) {\n"
         "                    decodedBufPos++;\n"
         "                }\n"
         "                continue;\n"
         "            }\n")
    once("                decodedBufPos--;\n            } else if (curChar == MESSAGE_MARATHON_TIME || curChar == MESSAGE_RACE_TIME) {",
         "                if (!OotfaV3_EndName(msgCtx, decodedBufPos)) {\n"
         "                    OotfaV3_AbortDecode(msgCtx, decodedBufPos);\n"
         "                    break;\n"
         "                }\n"
         "                decodedBufPos--;\n            } else if (curChar == MESSAGE_MARATHON_TIME || curChar == MESSAGE_RACE_TIME) {")
    once("    s16 textBoxType;\n\n    // clang-format off",
         "    s16 textBoxType;\n\n    sOotfaV3Active = false;\n\n    // clang-format off")
    return source


def _close_paren(text: str, opening: int) -> int:
    """Skip C string/comment contents while finding a macro's closing paren."""
    token = re.compile(r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*|[()]', re.S)
    depth = 0
    for match in token.finditer(text, opening):
        if match.group() == "(":
            depth += 1
        elif match.group() == ")":
            depth -= 1
            if depth == 0:
                return match.start()
    raise ValueError("Unbalanced source macro")


def replace_english_message(source: str, text_id: str, data: bytes) -> str:
    candidates = [(macro, f"{macro}({text_id},") for macro in ("DEFINE_MESSAGE", "DEFINE_MESSAGE_NES")]
    present = [(macro, marker) for macro, marker in candidates if marker in source]
    if len(present) != 1 or source.count(present[0][1]) != 1:
        raise ValueError(f"Expected one English message definition: {text_id}")
    macro, marker = present[0]
    start = source.index(marker)
    block_end = _close_paren(source, start + len(macro))
    messages = list(re.finditer(r"\bMSG\(", source[start:block_end]))
    if len(messages) != 4:
        raise ValueError("Expected four language arguments in source message")
    opening = start + messages[1].end() - 1
    closing = _close_paren(source, opening)
    # MSG appends END itself. Preserve only the compiled bytes before END;
    # extracted ROM padding belongs to the old bank, not the new C array.
    records = [record for record in decode_stream(data) if record["type"] != "padding"]
    wire = encode_stream(records)
    if not wire or wire[-1] != 2:
        raise ValueError("Compiled message is missing END")
    values = [f"0x{byte:02X}," for byte in wire[:-1]]
    body = "\n" + "\n".join("".join(values[i:i + 24]) for i in range(0, len(values), 24)) + "\n"
    return source[:opening + 1] + body + source[closing:]


def prepare(source_tree: Path, catalog_path: Path, translations: list[Path], output: Path,
            ids: list[str], apply_to: Path | None = None) -> dict:
    _protect_destination(output, source_tree)
    if apply_to is not None:
        _protect_destination(apply_to, source_tree)
    if output.exists() or output.is_symlink():
        raise FileExistsError('Use a fresh v3 generation directory; never overwrite prior outputs')
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('Select nonempty unique message IDs')
    original = _checked(source_tree / "src/code/z_message.c", MESSAGE_SHA)
    extracted = _checked(source_tree / EXTRACTED_PATH, EXTRACTED_SHA)
    if apply_to is not None:
        _checked(apply_to / "src/code/z_message.c", MESSAGE_SHA)
        _checked(apply_to / EXTRACTED_PATH, EXTRACTED_SHA)
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    escape_proof = verify_escape_unused(catalog)
    by_id = {entry["id"]: entry for entry in catalog["entries"]}
    from ootfa.translation import validate_translation_segments
    drafts = {}
    for path in translations:
        batch = json.loads(path.read_text(encoding="utf-8"))
        for entry in validate_translation_segments(catalog, batch):
            if entry["id"] in drafts:
                raise ValueError(f"Duplicate translation: {entry['id']}")
            drafts[entry["id"]] = entry
    selected = []
    lines = []
    for text_id in ids:
        source = by_id[text_id]
        draft = drafts[text_id]
        raw = encode_message(source["source_tokens"])
        if hashlib.sha256(raw).hexdigest() != source["source_sha256"] or draft["source_sha256"] != source["source_sha256"]:
            raise ValueError(f"Source binding mismatch: {text_id}")
        translated = deepcopy(source["source_tokens"])
        texts = iter(draft["texts"])
        joined = ""
        for token in translated:
            if token["type"] == "text":
                token["text"] = next(texts)
                joined += token["text"]
            elif token.get("name") in {"NEWLINE", "BOX_BREAK", "BOX_BREAK_DELAYED", "END"}:
                lines.append(joined)
                joined = ""
            elif token["type"] == "insert":
                joined += "NAME"
        selected.append((text_id, source, draft))
    output.mkdir(parents=True, exist_ok=True)
    font = compile_font_for_stream(ROOT / "assets/fonts/Vazirmatn-Regular.ttf", output / "font", lines)
    atlas = (output / "font/glyphs.i4").read_bytes()
    name_metrics = derive_name_metrics((ROOT / 'private/base-us-10.z64').read_bytes(), original)
    (output / 'stock-name-metrics.json').write_text(json.dumps(name_metrics, indent=2) + '\n')
    compiled = []
    for text_id, source, draft in selected:
        result = compile_stream(source["source_tokens"], draft["texts"], font, message_id=text_id)
        records = [r for r in decode_stream(result.data) if r["type"] != "padding"]
        wire = encode_stream(records)
        if len(wire) > 1280:
            raise ValueError(f"Compiled raw message exceeds stock msgBuf: {text_id}")
        extracted = replace_english_message(extracted, text_id, wire)
        (output / f"stream-{text_id}.json").write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n")
        compiled.append({"id": text_id, "raw_length": len(wire), "source_sha256": source["source_sha256"],
                         "stream_sha256": hashlib.sha256(wire).hexdigest(), "report": result.report})
    data = ["/* Original generated atlas and stream bounds; private output. */",
            f"#define OOTFA_V3_GLYPH_COUNT {font['glyph_count']}",
            "typedef struct { u16 textId; u16 rawLength; } OotfaV3Message;",
            "static const OotfaV3Message sOotfaV3Messages[] = {"]
    data += [f"    {{{entry['id']}, {entry['raw_length']}}}," for entry in compiled]
    data += ["};", "static const u8 sOotfaV3GlyphInk[OOTFA_V3_GLYPH_COUNT][4] = {"]
    data += ["    {" + ", ".join(map(str, i4_bounds(atlas[i:i+128]))) + "}," for i in range(0, len(atlas),128)]
    data += ["};", "static const u8 sOotfaV3NameInk[95][4] = {"]
    data += ["    {" + ", ".join(map(str, row['ink_bbox'])) + "}," for row in name_metrics['metrics']]
    data += ["};", "static const u8 sOotfaV3NameAllowed[95] = {"]
    data += ["    " + ", ".join('1' if chr(code) in NAME_CHARACTERS else '0' for code in range(32,127))]
    data += ["};", "static const u64 sOotfaV3Atlas[] = {"]
    data += ["    " + ", ".join("0x" + atlas[i:i + 8].hex() + "ULL" for i in range(start, min(start + 32, len(atlas)), 8)) + ","
             for start in range(0, len(atlas), 32)]
    data += ["};", ""]
    (output / "ootfa_v3_data.inc").write_text("\n".join(data), encoding="ascii")
    shutil.copyfile(HERE / "ootfa_v3_runtime.inc", output / "ootfa_v3_runtime.inc")
    patched = edit_source(original)
    (output / "z_message.c").write_text(patched, encoding="utf-8")
    (output / "message_data.h").write_text(extracted, encoding="utf-8")
    (output / "z_message.patch").write_text("".join(difflib.unified_diff(original.splitlines(True), patched.splitlines(True),
                                                            fromfile="a/src/code/z_message.c", tofile="b/src/code/z_message.c")))
    manifest = {"format": "ootfa-native-stream-v3-reconstructed", "status": "generated-not-built-or-emulator-validated",
                "source_revision": "14759abf9abb4295de142cdc1452998630ea70fb",
                "source_sha256": MESSAGE_SHA, "extracted_source_sha256": EXTRACTED_SHA,
                "escape_proof": escape_proof, "atlas_bytes": len(atlas), "glyph_count": font["glyph_count"],
                "messages": compiled, "reconstruction": True,
                "source_provenance": "Reconstructed from saved v2 source and historical v3 artifacts; new hashes",
                "native_gameplay_verified": False, "stock_name_ink_metrics": "stock-name-metrics.json",
                "shadow_policy": name_metrics['shadow_policy']}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    if apply_to is not None:
        _checked(apply_to / "src/code/z_message.c", MESSAGE_SHA)
        _checked(apply_to / EXTRACTED_PATH, EXTRACTED_SHA)
        for name in ("z_message.c", "ootfa_v3_data.inc", "ootfa_v3_runtime.inc"):
            shutil.copyfile(output / name, apply_to / "src/code" / name)
        shutil.copyfile(output / "message_data.h", apply_to / EXTRACTED_PATH)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, default=ROOT / "private/messages-catalog.json")
    parser.add_argument("--translation", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", action="append", dest="ids")
    parser.add_argument("--apply-to", type=Path)
    args = parser.parse_args()
    result = prepare(args.source, args.catalog, args.translation, args.output, args.ids or ["0x1095"], args.apply_to)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
