#!/usr/bin/env python3
"""Pinned source hooks for a name-only adapter. Generated retail source stays private."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PIN = "14759abf9abb4295de142cdc1452998630ea70fb"
CHOOSE = "src/overlays/gamestates/ovl_file_choose/z_file_choose.c"
NAMESET = "src/overlays/gamestates/ovl_file_choose/z_file_nameset.c"
SOURCE_HASHES = {
    CHOOSE: "8c36ec693ea81175a645b546e296beb411a84f627d60a61ee7ec26076d78837c",
    NAMESET: "e5b66375818f06a0fe1b3fb4fa711d9c0c4b8078bba6fdcbdaf5ad753f21fc13",
}


def once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("Pinned name hook differs: " + repr(old[:90]))
    return source.replace(old, new, 1)


def edit_choose(original: str) -> str:
    if hashlib.sha256(original.encode()).hexdigest() != SOURCE_HASHES[CHOOSE]:
        raise ValueError("Pinned pristine file-select source differs")
    source = original
    # Include after all original declarations/includes, before first function.
    first = source.index("void FileSelect_SetView(")
    source = source[:first] + '#define OOTFA_NAME_DEFINE_FILE_ATLAS\n#include "ootfa_name/file_select.inc"\n\n' + source[first:]
    anchor = '                MemCopy(&this->fileNames[this->buttonIndex][0], &emptyName, sizeof(emptyName));'
    source = once(source, anchor, anchor + '\n                this->fileNames[this->buttonIndex][0] = OOTFA_NAME_MARKER;\n'
                  '                { int ootfaNameI; for (ootfaNameI = 1; ootfaNameI < 8; ootfaNameI++)\n'
                  '                    this->fileNames[this->buttonIndex][ootfaNameI] = 0; }\n'
                  '                this->charPage = FS_CHAR_PAGE_ENG;')
    anchor = '''        for (vtxOffset = 0, i = 0; vtxOffset < 0x20; i++, vtxOffset += 4) {
            FileSelect_DrawCharacter(this->state.gfxCtx,
                                     sp54->fontBuf + this->fileNames[fileIndex][i] * FONT_CHAR_TEX_SIZE, vtxOffset);
        }'''
    source = once(source, anchor, '''        if (OotfaName_IsTagged(this->fileNames[fileIndex])) {
            OotfaName_DrawFileName(this, this->fileNames[fileIndex],
                                  &this->windowContentVtx[D_8081284C[fileIndex]], 80, 16);
        } else {
''' + anchor + '\n        }')
    return source


def edit_nameset(original: str) -> str:
    if hashlib.sha256(original.encode()).hexdigest() != SOURCE_HASHES[NAMESET]:
        raise ValueError("Pinned pristine name-entry source differs")
    source = once(original, 'void FileSelect_DrawCharacter(GraphicsContext* gfxCtx, void* texture, s16 vtx) {',
                  '#define OOTFA_NAME_ENTRY_ADAPTER\n#include "ootfa_name/file_select.inc"\n\n'
                  'void FileSelect_DrawCharacter(GraphicsContext* gfxCtx, void* texture, s16 vtx) {')
    anchor = '''    for (phi_s0 = 0, phi_v0 = 0; phi_s0 < 0x20; phi_s0 += 4, phi_v0++) {
        FileSelect_DrawCharacter(this->state.gfxCtx,
                                 font->fontBuf + this->fileNames[this->buttonIndex][phi_v0] * FONT_CHAR_TEX_SIZE,
                                 phi_s0);
    }'''
    source = once(source, anchor, '''    if (OotfaName_IsTagged(this->fileNames[this->buttonIndex])) {
        OotfaName_DrawFileName(this, this->fileNames[this->buttonIndex], &this->nameEntryVtx[4], 80, 16);
    } else {
''' + anchor + '\n    }')
    anchor = '    i = vtx = 0;\n\n    OPEN_DISPS(this->state.gfxCtx, "../z_file_nameset_PAL.c", 324);'
    source = once(source, anchor, '''    if (OotfaName_IsTagged(this->fileNames[this->buttonIndex])) {
        OotfaName_DrawKeyboard(this);
        return;
    }
''' + anchor)
    anchor = '    tmp = (this->newFileNameCharCount * 4) + 4;'
    source = once(source, anchor, '    tmp = ((this->newFileNameCharCount < 8 ? this->newFileNameCharCount : 7) * 4) + 4;')
    anchor = '    gSPVertex(POLY_OPA_DISP++, &this->nameEntryVtx[36], 8, 0);'
    source = once(source, anchor, '''    if (OotfaName_IsTagged(this->fileNames[this->buttonIndex])) OotfaName_EntryCursor(this);
''' + anchor)
    anchor = '    if (this->configMode == CM_NAME_ENTRY) {'
    source = once(source, anchor, '''    if (this->configMode == CM_NAME_ENTRY && OotfaName_IsTagged(this->fileNames[this->buttonIndex])) {
        OotfaName_HandleEntry(this);
    } else
''' + anchor)
    anchor = '''#if OOT_NTSC
    if (this->charPage <= FS_CHAR_PAGE_ENG) {
        if (CHECK_BTN_ALL(input->press.button, BTN_R)) {'''
    source = once(source, anchor, '''    if (OotfaName_IsTagged(this->fileNames[this->buttonIndex])) {
        OotfaName_Navigate(this);
        return;
    }
''' + anchor)
    source = once(source, '        this->configMode = CM_NAME_ENTRY;',
                  '        if (OotfaName_IsTagged(this->fileNames[this->buttonIndex])) {\n'
                  '            sOotfaNameKeyboardPage = 0;\n'
                  '            this->kbdX = this->charIndex = 12;\n'
                  '        }\n'
                  '        this->configMode = CM_NAME_ENTRY;')
    return source


def install(source_tree: Path, output: Path, atlas_dir: Path) -> dict:
    source_tree, output = source_tree.resolve(), output.resolve()
    if not output.is_relative_to((ROOT / "private").resolve()) or output.exists():
        raise ValueError("Output must be a fresh path under private/")
    if source_tree == output or source_tree in output.parents or output in source_tree.parents:
        raise ValueError("Source and destination trees must be isolated")
    sources = {key: (source_tree / key).read_text() for key in SOURCE_HASHES}
    patched = {CHOOSE: edit_choose(sources[CHOOSE]), NAMESET: edit_nameset(sources[NAMESET])}
    output.mkdir(parents=True)
    for key, contents in patched.items():
        destination = output / key
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(contents)
    include = output / Path(CHOOSE).parent / "ootfa_name"
    include.mkdir()
    for filename in ("core.h", "core.inc", "file_select.inc"):
        shutil.copyfile(HERE / filename, include / filename)
    for filename in ('metadata.inc','file_atlas.inc'):
        shutil.copyfile(atlas_dir / filename, include / filename)
    manifest = {"schema": "ootfa-name-source-hooks-v2", "pinned_commit": PIN,
                "pristine_source_sha256": SOURCE_HASHES,
                "outputs": {str(path.relative_to(output)): hashlib.sha256(path.read_bytes()).hexdigest()
                            for path in output.rglob("*") if path.is_file()},
                "scope": "file-select only; dialogue integration separately required"}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-tree", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--atlas-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(install(args.source_tree, args.output, args.atlas_dir), indent=2))
