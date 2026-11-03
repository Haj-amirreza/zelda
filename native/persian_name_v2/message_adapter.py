"""Compose packed-name hooks after the pinned native v6 message transform."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MESSAGE_SHA256 = "3fa1499928a708a90981aeeffc923eaf339bb36fd022ebb4e5ea8a286fecc161"


def once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("Pinned message-name anchor differs: " + repr(old[:100]))
    return source.replace(old, new, 1)


def edit_source(v6_source: str, pristine_source: str) -> str:
    if hashlib.sha256(pristine_source.encode()).hexdigest() != MESSAGE_SHA256:
        raise ValueError("Pinned pristine z_message.c differs")
    if 'ootfa_name/message.inc' in v6_source:
        raise ValueError("Packed-name message hooks are already installed")
    source = once(v6_source, '#include "ootfa_v6_runtime.inc"',
                  '#include "ootfa_v6_runtime.inc"\n#include "ootfa_name/message.inc"')
    source = once(source, '    OotfaV6_BeginDecode(play);',
                  '    OotfaV6_BeginDecode(play);\n    OotfaName_BeginMessageDecode();')
    source = once(source, '    s32 ootfaEscape;', '    s32 ootfaNameCount;\n    s32 ootfaEscape;')
    # The existing v6 EndName call remains entirely inside the legacy branch.
    for wide in (False, True):
        variable = 'curCharWide' if wide else 'curChar'
        prefix = 'MESSAGE_WIDE_' if wide else 'MESSAGE_'
        marker = f'            }} else if ({variable} == {prefix}NAME) {{'
        start = source.index(marker) + len(marker)
        end = source.index(f'            }} else if ({variable} == {prefix}MARATHON_TIME', start)
        body = source[start:end]
        if body.count('gSaveContext.save.info.playerData.playerName') < 2:
            raise ValueError('Pinned stock NAME conversion loop differs')
        flag = 'true' if wide else 'false'
        replacement = f'''
                if (OotfaName_IsTagged(gSaveContext.save.info.playerData.playerName)) {{
                    ootfaNameCount = OotfaName_DecodeMessage(play, decodedBufPos, {flag}, &charTexIdx);
                    if (ootfaNameCount < 1) {{
                        OotfaName_AbortMessageDecode(msgCtx, decodedBufPos, {flag});
                        break;
                    }}
                    decodedBufPos += ootfaNameCount - 1;
                }} else {{
''' + ''.join('    ' + line for line in body.splitlines(True)) + '                }\n'
        source = source[:start] + replacement + source[end:]
    for function, end_marker, decoded in (
        ('void Message_DrawTextWide(', '#endif\n\n/**', 'MSG_BUF_DECODED_WIDE'),
        ('void Message_DrawText(', 'void Message_LoadItemIcon(', 'MSG_BUF_DECODED'),
    ):
        start = source.index(function)
        end = source.index(end_marker, start)
        block = source[start:end]
        block = once(block, '    Gfx* gfx = *gfxP;', '    Gfx* gfx = *gfxP;\n    s32 ootfaNameDrawResult;')
        block = once(block, '    charTexIdx = 0;', '    charTexIdx = 0;\n    OotfaName_BeginMessageDraw();')
        anchor = f'        character = {decoded}[i];\n'
        block = once(block, anchor, anchor +
                     '        ootfaNameDrawResult = OotfaName_DrawMessage(play, i, charTexIdx, &gfx);\n'
                     '        if (ootfaNameDrawResult != 0) {\n'
                     '            charTexIdx += FONT_CHAR_TEX_SIZE;\n'
                     '            continue;\n'
                     '        }\n')
        source = source[:start] + block + source[end:]
    return source


def install_includes(output: Path, atlas_dir: Path) -> None:
    output = output.resolve()
    if not output.is_relative_to((ROOT / 'private').resolve()) or output.exists():
        raise ValueError('Message includes require a fresh destination under private/')
    output.mkdir(parents=True)
    for filename in ('core.h', 'core.inc', 'message.inc'):
        shutil.copyfile(HERE / filename, output / filename)
    shutil.copyfile(atlas_dir / 'metadata.inc', output / 'metadata.inc')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pristine', type=Path, required=True)
    parser.add_argument('--v6-source', type=Path, required=True)
    parser.add_argument('--atlas-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT / 'private').resolve()) or output.exists():
        raise ValueError('Message source requires a fresh destination under private/')
    patched = edit_source(args.v6_source.read_text(), args.pristine.read_text())
    output.mkdir(parents=True)
    (output/'z_message.c').write_text(patched)
    install_includes(output/'ootfa_name', args.atlas_dir)
    manifest = {'schema':'ootfa-packed-name-message-hooks-v2','pristine_sha256':MESSAGE_SHA256,
                'source_sha256':hashlib.sha256(patched.encode()).hexdigest()}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest))
