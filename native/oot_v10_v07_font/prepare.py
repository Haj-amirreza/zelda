#!/usr/bin/env python3
"""Install the independently pinned, Medium/pruned full-bank fit into a fresh tree.

Frozen v6a2 adapters are reused read-only. This module never changes historical
recipes, hashes, outputs, limits or native ABI. All retail outputs stay private.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
spec = importlib.util.spec_from_file_location('ootfa_v9_font_choice_driver', ROOT / 'scripts/fit_font_v07_exact.py')
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)
helpers = driver.load_legacy_helpers()
legacy = helpers.legacy
MESSAGE_SHA, EXTRACTED_SHA, EXTRACTED_PATH = helpers.MESSAGE_SHA, helpers.EXTRACTED_SHA, helpers.EXTRACTED_PATH
_checked = helpers._checked
layout_tokens = helpers.layout_tokens
PINS = HERE / 'fit-pins.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(source_tree: Path, catalog_path: Path, translations: list[Path], output: Path,
            apply_to: Path | None = None) -> dict:
    pins = json.loads(PINS.read_text())
    report_path = ROOT / pins['fit_report']
    if sha(report_path) != pins['fit_report_sha256']:
        raise ValueError('Fresh cluster fit differs from its independently pinned report')
    report = json.loads(report_path.read_text())
    layout = report['layout_policy']
    if sha(ROOT/layout['path']) != layout['sha256'] or layout != pins['layout_policy']:
        raise ValueError('Visual newline policy differs from the pinned fit')
    fit_dir = report_path.parent
    if (report['selected'] != 2112 or report['font_pixel_sizes']['regular07'] != 12 or
            [e['id'] for e in report['refused_messages']] != ['0x0300', '0x088B']):
        raise ValueError('Full text/12px primary fit gate is not satisfied')
    expected_inputs = {str((ROOT / name).resolve()): digest for name, digest in pins['translations'].items()}
    if {str(p.resolve()) for p in translations} != set(expected_inputs):
        raise ValueError('Translation inputs differ from the complete pinned bank plus fit revisions')
    for name, digest in expected_inputs.items():
        if sha(Path(name)) != digest:
            raise ValueError('Pinned translation input differs: ' + name)
    if sha(catalog_path) != pins['catalog_sha256']:
        raise ValueError('Source catalog differs')
    helpers._protect_destination(output, source_tree)
    if output.exists() or output.is_symlink():
        raise FileExistsError('Use a fresh cluster generation directory')
    if apply_to is not None:
        helpers._protect_destination(apply_to, source_tree)
        if output.resolve() == apply_to.resolve() or output.resolve() in apply_to.resolve().parents or apply_to.resolve() in output.resolve().parents:
            raise ValueError('Generated output and build tree overlap')
        _checked(apply_to / 'src/code/z_message.c', MESSAGE_SHA)
        _checked(apply_to / EXTRACTED_PATH, EXTRACTED_SHA)
    original = _checked(source_tree / 'src/code/z_message.c', MESSAGE_SHA)
    extracted = _checked(source_tree / EXTRACTED_PATH, EXTRACTED_SHA)
    patched = helpers.edit_source(original)
    for name in ('data', 'runtime'):
        before = f'ootfa_v6_{name}.inc'
        if patched.count(before) != 1:
            raise ValueError('Expected one original adapter include: ' + before)
        patched = patched.replace(before, f'ootfa_v9_{name}.inc')
    end_call = 'Message_DrawTextboxIcon(play, &gfx, R_TEXTBOX_END_XPOS, R_TEXTBOX_END_YPOS);'
    if patched.count(end_call) != 2:
        raise ValueError('Expected exactly two stock end-marker callsites')
    patched = patched.replace(end_call,
        'Message_DrawTextboxIcon(play, &gfx, R_TEXTBOX_END_XPOS, OotfaV8_EndIconY(R_TEXTBOX_END_YPOS));')
    catalog = json.loads(catalog_path.read_text())
    source_entries = {e['id']: e for e in catalog['entries']}
    for identifier in ('0x0300', '0x088B'):
        if any(t['type'] == 'text' and t['text'] for t in source_entries[identifier]['source_tokens']):
            raise ValueError('A refused BACKGROUND message unexpectedly contains text')
    output.mkdir(parents=True)
    atlas = (fit_dir / 'glyphs.i4').read_bytes()
    shifts = json.loads((fit_dir / 'glyph-row-shifts.json').read_text())
    if (hashlib.sha256(atlas).hexdigest() != report['atlas_sha256'] or
            len(atlas) != report['glyph_count'] * 128 or len(shifts) != report['glyph_count'] or
            any(type(v) is not int or not -16 <= v <= 16 for v in shifts)):
        raise ValueError('Cluster atlas/row table differs from bounded fit metadata')
    # Every compacted index must preserve the precise source cell and bearing.
    source_map_path = fit_dir / 'glyph-source-map.json'
    icon_map_path = fit_dir / 'icon-glyph-map.json'
    if sha(source_map_path) != report['source_map_sha256'] or sha(icon_map_path) != report['icon_map_sha256']:
        raise ValueError('Compaction proof changed')
    profiles, remap = {}, {}
    for key in report['font_pixel_sizes']:
        for name, expected in report['font_artifacts'][key].items():
            if sha(fit_dir/key/name) != expected:
                raise ValueError('Chosen font artifact differs from fit: '+key+'/'+name)
        profiles[key] = {'metadata': json.loads((fit_dir/key/'font.json').read_text()),
                         'atlas': (fit_dir/key/'glyphs.i4').read_bytes()}
    for row in json.loads(source_map_path.read_text()):
        key, old, new = row['font_key'], row['old_index'], row['new_index']
        profile = profiles[key]
        original_cell = profile['atlas'][old*128:(old+1)*128]
        meta = profile['metadata']['glyphs'][old]
        if ((key, old) in remap or not 0 <= new < len(shifts) or
                row['character'] != meta['character'] or row['advance'] != meta['advance'] or
                atlas[new*128:(new+1)*128] != original_cell or
                shifts[new] != meta.get('texture_shift_y', 0) or
                hashlib.sha256(original_cell).hexdigest() != row['cell_sha256']):
            raise ValueError('Pruning changed a cell or row bearing')
        remap[(key, old)] = new
    icon_map = json.loads(icon_map_path.read_text())
    from ootfa.rom import read_dma_table, extract_dma_file, FONT_DMA_INDEX
    base = (ROOT/'private/base-us-10.z64').read_bytes()
    stock = extract_dma_file(base, read_dma_table(base)[FONT_DMA_INDEX])
    if len(icon_map) != 12:
        raise ValueError('Resident stock icon map must have12entries')
    for code, index in enumerate(icon_map, 0x9F):
        if index == 0xFFFF:
            continue
        source_index = code-0x20
        if not 0 <= index < len(shifts) or atlas[index*128:(index+1)*128] != stock[source_index*128:(source_index+1)*128] or shifts[index] != 0:
            raise ValueError('Resident header sprite differs from original stock pixels')
    for name in ('glyphs.i4', 'glyph-row-shifts.json', 'icon-glyph-map.json', 'glyph-source-map.json'):
        shutil.copyfile(fit_dir/name, output/name)
    from ootfa.translation import validate_translation_segments
    drafts = {}
    for path in translations:
        drafts.update({e['id']:e for e in validate_translation_segments(catalog,json.loads(path.read_text()))})
    numeric_metrics = legacy.derive_name_metrics(base, original)['metrics']
    compiled, choices, used_indices = [], [], set()
    from ootfa.stream_v6 import decode_stream, encode_stream
    for item in report['selected_messages']:
        identifier = item['id']
        value = json.loads((fit_dir / f'stream-{identifier}.json').read_text())
        wire = bytes.fromhex(value['data_hex'])
        records = decode_stream(wire)
        used_indices.update(r['glyph_index'] for r in records if r['type'] == 'glyph')
        if 0x086D <= int(identifier, 16) <= 0x087C:
            for record in records:
                if record['type'] == 'stock_icon':
                    code = record['stock_code']
                    if not 0x9F <= code <= 0xAA or icon_map[code-0x9F] == 0xFFFF:
                        raise ValueError('Required OCARINA icon has no immutable pixels')
                    used_indices.add(icon_map[code-0x9F])
        tokens, reflow = layout_tokens(source_entries[identifier])
        if (len(wire) != item['raw_length'] or len(wire) > 8192 or
                hashlib.sha256(wire).hexdigest() != item['stream_sha256'] or
                encode_stream(records) != wire or
                helpers.source_controls(records) != [t for t in tokens if t['type'] not in {'text', 'padding'}]):
            raise ValueError('Fitted wire/control/hash differs: ' + identifier)
        if value['profile'] != item['profile'] or item['source_sha256'] != source_entries[identifier]['source_sha256']:
            raise ValueError('Source/profile binding differs: ' + identifier)
        # Recompile from pinned authoring and the chosen real font, then map
        # indices again. This proves word/reveal/control identity beyond hashes.
        key = item['font_key']
        font = profiles[key]['metadata']
        rebuilt, failures = driver.compile_profile(source_entries[identifier], drafts[identifier], font, numeric_metrics, helpers)
        if rebuilt is None or rebuilt['profile'] != item['profile']:
            raise ValueError('Chosen font profile cannot reproduce the pinned fit')
        for record in rebuilt['records']:
            if record['type'] == 'glyph':
                record['glyph_index'] = remap[(key,record['glyph_index'])]
        if encode_stream(rebuilt['records']) != wire:
            raise ValueError('Pruned wire changed authoring/reveal/coordinates: '+identifier)
        choices.extend(helpers.choice_metadata(identifier, value))
        extracted = helpers.replace_english_message(extracted, identifier, wire)
        shutil.copyfile(fit_dir / f'stream-{identifier}.json', output / f'stream-{identifier}.json')
        compiled.append({**item, 'style': {'normal': 0, 'compact': 1, 'dense': 2}[item['profile']],
                         'icon_offset': 0 if item['profile'] == 'normal' else 2,
                         'declared_reflow': reflow})
    if choices != report['choices']:
        raise ValueError('Measured choice metadata differs from fit')
    if used_indices != set(range(len(shifts))):
        raise ValueError('Pruned atlas contains unused cells, holes or invalid indices')
    metrics = legacy.derive_name_metrics((ROOT / 'private/base-us-10.z64').read_bytes(), original)
    (output / 'stock-name-metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')
    data = ['/* New v9 pruned Medium atlas; internal v6 ABI names intentionally retained. */',
            f'#define OOTFA_V6_GLYPH_COUNT {len(shifts)}',
            'typedef struct { u16 textId; u16 rawLength; u8 compact; u8 iconOffset; } OotfaV6Message;',
            'static const OotfaV6Message sOotfaV6Messages[] = {']
    data += [f"    {{{e['id']}, {e['raw_length']}, {e['style']}, {e['icon_offset']}}}," for e in compiled]
    data += ['};', 'typedef struct { u16 textId; u16 rawStart; u8 count; u8 x; u8 y[3]; } OotfaV6Choice;',
             'static const OotfaV6Choice sOotfaV6Choices[] = {']
    for choice in choices:
        ys = choice['y'] + [0] * (3-choice['count'])
        data.append(f"    {{{choice['id']}, {choice['raw_start']}, {choice['count']}, {choice['x']}, {{{', '.join(map(str, ys))}}}}},")
    data += ['};', 'static const u16 sOotfaV8IconGlyph[12] = {',
             '    ' + ', '.join(map(str,icon_map)), '};', 'static const s8 sOotfaV7GlyphRowShift[OOTFA_V6_GLYPH_COUNT] = {',
             '    ' + ', '.join(map(str, shifts)), '};',
             'static const u8 sOotfaV6GlyphInk[OOTFA_V6_GLYPH_COUNT][4] = {']
    data += ['    {' + ', '.join(map(str, legacy.i4_bounds(atlas[i:i+128]))) + '},' for i in range(0, len(atlas), 128)]
    data += ['};', 'static const u8 sOotfaV6NameInk[95][4] = {']
    data += ['    {' + ', '.join(map(str, row['ink_bbox'])) + '},' for row in metrics['metrics']]
    data += ['};', 'static const u8 sOotfaV6NameAllowed[95] = {',
             '    ' + ', '.join('1' if chr(c) in legacy.NAME_CHARACTERS else '0' for c in range(32, 127)),
             '};', 'static const u64 sOotfaV6Atlas[] = {']
    data += ['    ' + ', '.join('0x' + atlas[i:i+8].hex() + 'ULL' for i in range(start, min(start+32, len(atlas)), 8)) + ',' for start in range(0, len(atlas), 32)]
    data += ['};', '']
    (output / 'ootfa_v9_data.inc').write_text('\n'.join(data), encoding='ascii')
    shutil.copyfile(HERE / 'ootfa_v9_runtime.inc', output / 'ootfa_v9_runtime.inc')
    (output / 'z_message.c').write_text(patched)
    (output / 'message_data.h').write_text(extracted)
    manifest = {'format': 'ootfa-native-stream-v9-font-choice', 'status': 'generated-not-built',
                'messages': compiled, 'refused': report['refused_messages'], 'choices': choices,
                'glyph_count': len(shifts), 'atlas_bytes': len(atlas), 'row_shift_table_bytes': len(shifts),
                'font_profiles': report['font_profiles'], 'font_pixel_sizes': report['font_pixel_sizes'],
                'icon_glyph_map': icon_map, 'raw_buffer_bytes': 8192,
                'fit_report_sha256': pins['fit_report_sha256'], 'native_gameplay_verified': False,
                'source_revision': '14759abf9abb4295de142cdc1452998630ea70fb'}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    if apply_to is not None:
        for name in ('z_message.c', 'ootfa_v9_data.inc', 'ootfa_v9_runtime.inc'):
            shutil.copyfile(output / name, apply_to / 'src/code' / name)
        shutil.copyfile(output / 'message_data.h', apply_to / EXTRACTED_PATH)
    return manifest
