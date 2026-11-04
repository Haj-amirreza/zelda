#!/usr/bin/env python3
"""Install the independently pinned, full-bank cluster fit into a fresh tree.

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
spec = importlib.util.spec_from_file_location('ootfa_v7_fit_driver', ROOT / 'scripts/fit_cluster_bank.py')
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
    fit_dir = report_path.parent
    if (report['selected'] != 2112 or report['normal_pixel_size'] != 11 or
            report['compact_pixel_size'] != 11 or
            [e['id'] for e in report['refused_messages']] != ['0x0300', '0x088B']):
        raise ValueError('Full text/11px fit gate is not satisfied')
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
        patched = patched.replace(before, f'ootfa_v7_{name}.inc')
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
    # Independently recompute both atlas and per-index bearing from the font files.
    normal = json.loads((fit_dir / 'font-normal/font.json').read_text())
    compact = json.loads((fit_dir / 'font-compact/font.json').read_text())
    actual_atlas, index_map, actual_shifts = driver.combine_cluster_atlases(normal, compact,
        (fit_dir / 'font-normal/glyphs.i4').read_bytes(), (fit_dir / 'font-compact/glyphs.i4').read_bytes())
    if actual_atlas != atlas or actual_shifts != shifts or {str(k): v for k, v in index_map.items()} != report['compact_index_map']:
        raise ValueError('Combined pixels/bearings differ from profile metadata')
    for name in ('glyphs.i4', 'glyph-row-shifts.json'):
        shutil.copyfile(fit_dir / name, output / name)
    compiled, choices = [], []
    from ootfa.stream_v5 import decode_stream, encode_stream
    for item in report['selected_messages']:
        identifier = item['id']
        value = json.loads((fit_dir / f'stream-{identifier}.json').read_text())
        wire = bytes.fromhex(value['data_hex'])
        records = decode_stream(wire)
        tokens, reflow = layout_tokens(source_entries[identifier])
        if (len(wire) != item['raw_length'] or len(wire) > 8192 or
                hashlib.sha256(wire).hexdigest() != item['stream_sha256'] or
                encode_stream(records) != wire or
                helpers.source_controls(records) != [t for t in tokens if t['type'] not in {'text', 'padding'}]):
            raise ValueError('Fitted wire/control/hash differs: ' + identifier)
        if value['profile'] != item['profile'] or item['source_sha256'] != source_entries[identifier]['source_sha256']:
            raise ValueError('Source/profile binding differs: ' + identifier)
        choices.extend(helpers.choice_metadata(identifier, value))
        extracted = helpers.replace_english_message(extracted, identifier, wire)
        shutil.copyfile(fit_dir / f'stream-{identifier}.json', output / f'stream-{identifier}.json')
        compiled.append({**item, 'style': {'normal': 0, 'compact': 1, 'dense': 2}[item['profile']],
                         'icon_offset': 0 if item['profile'] == 'normal' else 2,
                         'declared_reflow': reflow})
    if choices != report['choices']:
        raise ValueError('Measured choice metadata differs from fit')
    metrics = legacy.derive_name_metrics((ROOT / 'private/base-us-10.z64').read_bytes(), original)
    (output / 'stock-name-metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')
    data = ['/* New v7 cluster atlas; internal v6 ABI names intentionally retained. */',
            f'#define OOTFA_V6_GLYPH_COUNT {len(shifts)}',
            'typedef struct { u16 textId; u16 rawLength; u8 compact; u8 iconOffset; } OotfaV6Message;',
            'static const OotfaV6Message sOotfaV6Messages[] = {']
    data += [f"    {{{e['id']}, {e['raw_length']}, {e['style']}, {e['icon_offset']}}}," for e in compiled]
    data += ['};', 'typedef struct { u16 textId; u16 rawStart; u8 count; u8 x; u8 y[3]; } OotfaV6Choice;',
             'static const OotfaV6Choice sOotfaV6Choices[] = {']
    for choice in choices:
        ys = choice['y'] + [0] * (3-choice['count'])
        data.append(f"    {{{choice['id']}, {choice['raw_start']}, {choice['count']}, {choice['x']}, {{{', '.join(map(str, ys))}}}}},")
    data += ['};', 'static const s8 sOotfaV7GlyphRowShift[OOTFA_V6_GLYPH_COUNT] = {',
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
    (output / 'ootfa_v7_data.inc').write_text('\n'.join(data), encoding='ascii')
    shutil.copyfile(HERE / 'ootfa_v7_runtime.inc', output / 'ootfa_v7_runtime.inc')
    (output / 'z_message.c').write_text(patched)
    (output / 'message_data.h').write_text(extracted)
    manifest = {'format': 'ootfa-native-stream-v7-clusters', 'status': 'generated-not-built',
                'messages': compiled, 'refused': report['refused_messages'], 'choices': choices,
                'glyph_count': len(shifts), 'atlas_bytes': len(atlas), 'row_shift_table_bytes': len(shifts),
                'normal_pixel_size': 11, 'compact_pixel_size': 11, 'raw_buffer_bytes': 8192,
                'fit_report_sha256': pins['fit_report_sha256'], 'native_gameplay_verified': False,
                'source_revision': '14759abf9abb4295de142cdc1452998630ea70fb'}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    if apply_to is not None:
        for name in ('z_message.c', 'ootfa_v7_data.inc', 'ootfa_v7_runtime.inc'):
            shutil.copyfile(output / name, apply_to / 'src/code' / name)
        shutil.copyfile(output / 'message_data.h', apply_to / EXTRACTED_PATH)
    return manifest
