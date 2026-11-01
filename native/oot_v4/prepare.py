#!/usr/bin/env python3
"""Pin, fit and install bounded v4 streams in a fresh private source tree.

The normal atlas/old selected bytes are preserved. Compact messages use a second
atlas and measured rows; source controls and page boundaries remain unchanged.
All generated source containing retail data stays under ignored private/.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

from ootfa.messages import encode_message
from ootfa.stream import StreamError
from ootfa.stream_v3 import (compile_font_for_stream, compile_stream, decode_stream,
                             encode_stream, verify_escape_unused)
from ootfa.translation import validate_translation_segments

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = importlib.util.spec_from_file_location('ootfa_v4_legacy_prepare', HERE.parent / 'oot_v3/prepare.py')
legacy = importlib.util.module_from_spec(SPEC)
_import_path = sys.path[:]
try:
    SPEC.loader.exec_module(legacy)
finally:
    # The historical script prepends its own folder for name_metrics. Do not
    # let that redirect v4 build/test discovery back into the v3 folder.
    sys.path[:] = _import_path
MESSAGE_SHA = legacy.MESSAGE_SHA
EXTRACTED_SHA = legacy.EXTRACTED_SHA
EXTRACTED_PATH = legacy.EXTRACTED_PATH
_checked = legacy._checked
replace_english_message = legacy.replace_english_message


def _protect_destination(destination: Path, source: Path) -> None:
    legacy._protect_destination(destination, source)
    resolved = destination.resolve()
    if not resolved.is_relative_to((ROOT / 'private').resolve()):
        raise ValueError('Generated retail source must stay in ignored private/')
    for tree in (source, ROOT / 'private/builds/oot-v3-sample-20261030',
                 ROOT / 'private/ootfa-v3-sample-20261030-generated'):
        tree = tree.resolve()
        if resolved == tree or tree in resolved.parents or resolved in tree.parents:
            raise ValueError('Refusing to overwrite a protected pristine or v0.5 tree')


def edit_source(original: str) -> str:
    """Reuse tested v3 draw hooks, then install only pinned NTSC NES raw hooks."""
    source = legacy.edit_source(original).replace('OotfaV3', 'OotfaV4').replace('OOTFA_V3', 'OOTFA_V4')
    source = source.replace('ootfa_v3_', 'ootfa_v4_')

    def once(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError('Expected one v4 source anchor: ' + repr(old[:100]))
        source = source.replace(old, new, 1)

    once('#define MSG_BUF (font->msgBuf)', '#define MSG_BUF OotfaV4_Raw(font)')
    once('    sOotfaV4Active = false;\n\n    // clang-format off',
         '    sOotfaV4Active = false;\n    sOotfaV4UsingExpandedRaw = false;\n'
         '    sOotfaV4LoadError = false;\n\n    // clang-format off')
    start = source.index('            Message_FindMessageNES(play, textId);')
    end = source.index('\n        }\n#else\n', start)
    block = source[start:end]
    callback = 'if ((B_80121220 != NULL) && (B_80121220->unk_68 != NULL) && B_80121220->unk_68(&play->msgCtx.font)) {'
    if block.count(callback) != 1:
        raise ValueError('Pinned NTSC NES callback anchor differs')
    block = block.replace(callback,
        'if (!OotfaV4_IsBoundMessage(play) && (B_80121220 != NULL) &&\n'
        '                (B_80121220->unk_68 != NULL) && B_80121220->unk_68(&play->msgCtx.font)) {')
    for indent in ('                                 ', '                             '):
        old = ('DMA_REQUEST_SYNC(MSG_BUF, (uintptr_t)_nes_message_data_staticSegmentRomStart + font->msgOffset,\n'
               + indent + 'font->msgLength, "../z_message_PAL.c", UNK_LINE);')
        if block.count(old) != 1:
            raise ValueError('Pinned NTSC NES DMA anchor differs')
        block = block.replace(old,
            'OotfaV4_LoadRaw(play, (uintptr_t)_nes_message_data_staticSegmentRomStart + font->msgOffset,\n'
            + indent + 'font->msgLength);')
    source = source[:start] + block + source[end:]
    return source


def lines_for(entries, drafts):
    lines = []
    for entry in entries:
        texts = iter(drafts[entry['id']]['texts'])
        joined = ''
        for token in entry['source_tokens']:
            if token['type'] == 'text':
                joined += next(texts)
            elif token.get('name') in {'NEWLINE', 'BOX_BREAK', 'BOX_BREAK_DELAYED', 'END'}:
                lines.append(joined)
                joined = ''
            elif token['type'] == 'insert':
                joined += 'NAME'
        if joined:
            lines.append(joined)
    return lines


def source_controls(records):
    # The wire stores positioned controller icons but preserves the original
    # icon code. Every other control/insert must be byte-for-byte equivalent.
    from ootfa.messages import ICONS
    return [({'type': 'icon', 'name': ICONS[r['stock_code']]}
             if r['type'] == 'stock_icon' else r)
            for r in records if r['type'] not in {'glyph', 'anchor', 'padding'}]


def compile_profile(entry, draft, normal, compact, compact_offset):
    failures = {}
    for label, font, options in (
        ('normal', normal, {}),
        ('compact', compact, dict(compact_layout=True, max_lines=4, line_height=14)),
    ):
        try:
            result = compile_stream(entry['source_tokens'], draft['texts'], font,
                                    message_id=entry['id'], raw_limit=8192, **options)
        except StreamError as error:
            failures[label] = str(error)
            continue
        records = [deepcopy(r) for r in result.records if r['type'] != 'padding']
        expected = [t for t in entry['source_tokens'] if t['type'] not in {'text', 'padding'}]
        if source_controls(records) != expected:
            raise ValueError('Source controls changed: ' + entry['id'])
        if label == 'compact':
            for record in records:
                if record['type'] == 'glyph':
                    record['glyph_index'] += compact_offset
        wire = encode_stream(records)
        # The actual bank pads each message to four bytes. This is a DMA bound,
        # distinct from END length. Never accept an8192+ padding overflow.
        if ((len(wire) + 3) & ~3) > 8192:
            failures[label] = 'Aligned DMA exceeds8192'
            continue
        value = result.to_dict()
        value.update(data_hex=wire.hex(), records=records, profile=label)
        value['report']['glyph_index_offset'] = compact_offset if label == 'compact' else 0
        return value, failures
    return None, failures


def prepare(source_tree: Path, catalog_path: Path, translations: list[Path], output: Path,
            apply_to: Path | None = None) -> dict:
    _protect_destination(output, source_tree)
    if apply_to is not None:
        _protect_destination(apply_to, source_tree)
        if output.resolve() == apply_to.resolve() or output.resolve() in apply_to.resolve().parents or apply_to.resolve() in output.resolve().parents:
            raise ValueError('Generated output and build tree must be separate')
    if output.exists() or output.is_symlink():
        raise FileExistsError('Use a fresh v4 output; prior outputs are immutable')
    original = _checked(source_tree / 'src/code/z_message.c', MESSAGE_SHA)
    extracted = _checked(source_tree / EXTRACTED_PATH, EXTRACTED_SHA)
    if apply_to is not None:
        _checked(apply_to / 'src/code/z_message.c', MESSAGE_SHA)
        _checked(apply_to / EXTRACTED_PATH, EXTRACTED_SHA)
    patched = edit_source(original)
    catalog = json.loads(catalog_path.read_text())
    escape_proof = verify_escape_unused(catalog)
    drafts = {}
    for path in translations:
        for entry in validate_translation_segments(catalog, json.loads(path.read_text())):
            if entry['id'] in drafts:
                raise ValueError('Duplicate draft: ' + entry['id'])
            drafts[entry['id']] = entry
    internal = [e['id'] for e in catalog['entries'] if e.get('internal')]
    if internal != ['0xFFFD']:
        raise ValueError('Unexpected internal-message selection')
    entries = [e for e in catalog['entries'] if not e.get('internal')]
    by_id = {e['id']: e for e in entries}
    for entry in entries:
        if entry['id'] not in drafts:
            raise ValueError('Missing draft: ' + entry['id'])
        if hashlib.sha256(encode_message(entry['source_tokens'])).hexdigest() != entry['source_sha256'] or drafts[entry['id']]['source_sha256'] != entry['source_sha256']:
            raise ValueError('Source binding differs: ' + entry['id'])
    selected = json.loads((HERE.parent / 'oot_v3/supported-ids.json').read_text())
    old_ids = selected['ids']
    id_hash = hashlib.sha256(('\n'.join(old_ids) + '\n').encode('ascii')).hexdigest()
    if len(old_ids) != 1319 or id_hash != '53a6d0566d1375c1afd02118ddc36325c876e7b4b3faf65f4946273274c5e91b':
        raise ValueError('Pinned v0.5 selection changed')
    output.mkdir(parents=True)
    font_path = ROOT / 'assets/fonts/Vazirmatn-Regular.ttf'
    normal = compile_font_for_stream(font_path, output / 'font-normal', lines_for([by_id[i] for i in old_ids], drafts))
    compact = compile_font_for_stream(font_path, output / 'font-compact', lines_for(entries, drafts), max_pixel_size=12)
    atlas_normal = (output / 'font-normal/glyphs.i4').read_bytes()
    reference_atlas = ROOT / 'private/ootfa-v3-sample-20261030-generated/font/glyphs.i4'
    if reference_atlas.exists() and reference_atlas.read_bytes() != atlas_normal:
        raise ValueError('Normal atlas differs from approved v0.5; explicit re-review required')
    # max_pixel_size=14 is an upper bound. The approved corpus atlas actually
    # selected12px to fit every glyph in16x16. Preserve those exact cells.
    if normal['pixel_size'] != 12 or compact['pixel_size'] != 12:
        raise ValueError('Unexpected atlas pixel size')
    atlas = atlas_normal + (output / 'font-compact/glyphs.i4').read_bytes()
    glyph_count = normal['glyph_count'] + compact['glyph_count']
    if glyph_count > 65536 or len(atlas) != glyph_count * 128:
        raise ValueError('Combined atlas outside wire capacity')
    (output / 'glyphs.i4').write_bytes(atlas)
    compiled, refused, results = [], [], []
    for entry in entries:
        identifier = entry['id']
        value, failures = compile_profile(entry, drafts[identifier], normal, compact, normal['glyph_count'])
        if value is None:
            refused.append({'id': identifier, 'reasons': failures})
            continue
        wire = bytes.fromhex(value['data_hex'])
        extracted = replace_english_message(extracted, identifier, wire)
        (output / f'stream-{identifier}.json').write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
        compiled.append({'id': identifier, 'raw_length': len(wire), 'compact': value['profile'] == 'compact',
                         'source_sha256': entry['source_sha256'], 'stream_sha256': hashlib.sha256(wire).hexdigest(),
                         'report': value['report']})
        results.append({'id': identifier, 'profile': value['profile'], 'earlier_failures': failures})
    ids = [e['id'] for e in compiled]
    lost = sorted(set(old_ids) - set(ids))
    if lost:
        raise ValueError('Previously selected messages were lost: ' + repr(lost))
    # An available accepted sample is an independent byte reference, not an
    # input to translation generation. Prove all1319 older wires remain exact.
    old_output = reference_atlas.parents[1]
    old_wires_verified = 0
    if reference_atlas.exists():
        for identifier in old_ids:
            previous = json.loads((old_output / f'stream-{identifier}.json').read_text())
            previous_wire = encode_stream([r for r in decode_stream(bytes.fromhex(previous['data_hex'])) if r['type'] != 'padding'])
            current = json.loads((output / f'stream-{identifier}.json').read_text())
            if previous_wire != bytes.fromhex(current['data_hex']):
                raise ValueError('Previously accepted wire changed: ' + identifier)
            old_wires_verified += 1
    name_metrics = legacy.derive_name_metrics((ROOT / 'private/base-us-10.z64').read_bytes(), original)
    (output / 'stock-name-metrics.json').write_text(json.dumps(name_metrics, indent=2) + '\n')
    data = ['/* Original generated v4 atlas and bounded stream metadata; private output. */',
            f'#define OOTFA_V4_GLYPH_COUNT {glyph_count}',
            'typedef struct { u16 textId; u16 rawLength; u8 compact; } OotfaV4Message;',
            'static const OotfaV4Message sOotfaV4Messages[] = {']
    data += [f"    {{{e['id']}, {e['raw_length']}, {int(e['compact'])}}}," for e in compiled]
    data += ['};', 'static const u8 sOotfaV4GlyphInk[OOTFA_V4_GLYPH_COUNT][4] = {']
    data += ['    {' + ', '.join(map(str, legacy.i4_bounds(atlas[i:i+128]))) + '},' for i in range(0, len(atlas), 128)]
    data += ['};', 'static const u8 sOotfaV4NameInk[95][4] = {']
    data += ['    {' + ', '.join(map(str, row['ink_bbox'])) + '},' for row in name_metrics['metrics']]
    data += ['};', 'static const u8 sOotfaV4NameAllowed[95] = {',
             '    ' + ', '.join('1' if chr(c) in legacy.NAME_CHARACTERS else '0' for c in range(32, 127)),
             '};', 'static const u64 sOotfaV4Atlas[] = {']
    data += ['    ' + ', '.join('0x' + atlas[i:i+8].hex() + 'ULL' for i in range(start, min(start+32, len(atlas)), 8)) + ',' for start in range(0, len(atlas), 32)]
    data += ['};', '']
    (output / 'ootfa_v4_data.inc').write_text('\n'.join(data), encoding='ascii')
    shutil.copyfile(HERE / 'ootfa_v4_runtime.inc', output / 'ootfa_v4_runtime.inc')
    (output / 'z_message.c').write_text(patched)
    (output / 'message_data.h').write_text(extracted)
    (output / 'z_message.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True), patched.splitlines(True), fromfile='a/src/code/z_message.c', tofile='b/src/code/z_message.c')))
    manifest = {'format': 'ootfa-native-stream-v4', 'status': 'generated-not-built',
                'source_revision': '14759abf9abb4295de142cdc1452998630ea70fb',
                'source_sha256': MESSAGE_SHA, 'extracted_source_sha256': EXTRACTED_SHA,
                'escape_proof': escape_proof, 'messages': compiled, 'refused': refused,
                'internal_preserved': internal,
                'fit_results': results, 'atlas_bytes': len(atlas), 'glyph_count': glyph_count,
                'normal_glyph_count': normal['glyph_count'], 'compact_glyph_count': compact['glyph_count'],
                'normal_pixel_size': normal['pixel_size'], 'compact_pixel_size': compact['pixel_size'],
                'normal_atlas_matches_v05': reference_atlas.exists(),
                'old_v05_wires_verified': old_wires_verified,
                'added_ids': sorted(set(ids) - set(old_ids)), 'lost_ids': lost,
                'selected_id_sha256': hashlib.sha256(('\n'.join(ids) + '\n').encode('ascii')).hexdigest(),
                'native_gameplay_verified': False, 'raw_buffer_bytes': 8192,
                'shadow_policy': name_metrics['shadow_policy']}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    if apply_to is not None:
        _checked(apply_to / 'src/code/z_message.c', MESSAGE_SHA)
        _checked(apply_to / EXTRACTED_PATH, EXTRACTED_SHA)
        for name in ('z_message.c', 'ootfa_v4_data.inc', 'ootfa_v4_runtime.inc'):
            shutil.copyfile(output / name, apply_to / 'src/code' / name)
        shutil.copyfile(output / 'message_data.h', apply_to / EXTRACTED_PATH)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--catalog', type=Path, default=ROOT / 'private/messages-catalog.json')
    parser.add_argument('--translation', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply-to', type=Path)
    args = parser.parse_args()
    result = prepare(args.source, args.catalog, args.translation, args.output, args.apply_to)
    print(json.dumps({k: v for k, v in result.items() if k not in {'messages', 'refused', 'fit_results', 'added_ids'}}, indent=2))
    print(json.dumps({'selected': len(result['messages']), 'added': len(result['added_ids']), 'refused': len(result['refused'])}))


if __name__ == '__main__':
    main()
