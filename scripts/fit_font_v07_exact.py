#!/usr/bin/env python3
"""Fit the selected native12px Medium without whole-font shrinking.

The alpha1 pipeline and outputs stay frozen. Every remapped glyph retains exact
pixels and vertical bearing; source controls, coordinates and reveals stay exact.
"""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from fit_cluster_bank import load_legacy_helpers, BANK, REVISIONS, CATALOG, SOURCE
from ootfa.font_profile_v07_exact import compile_font_for_stream
from ootfa.stream_v6 import encode_stream, decode_stream
from ootfa.translation import validate_translation_segments
from font_choice_profile import compile_profile, LAYOUT_POLICY
from ootfa.rom import read_dma_table, extract_dma_file, FONT_DMA_INDEX


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fit(output: Path):
    output = output.resolve()
    if not output.is_relative_to(ROOT / 'private') or output.exists():
        raise ValueError('Use a fresh private output directory')
    catalog = json.loads(CATALOG.read_text())
    inputs = [BANK, REVISIONS]
    for filename in ('dialogue-fixes.json', 'fit-bold-revisions.json'):
        language = ROOT / 'translations/font-quality-20261104' / filename
        if language.exists():
            inputs.append(language)
    inputs.append(ROOT / 'translations/font-choice-20261104/fit-revisions.json')
    inputs.append(ROOT / 'translations/font-v07-exact-20261104/fit-revisions.json')
    drafts = {}
    for path in inputs:
        for entry in validate_translation_segments(catalog, json.loads(path.read_text())):
            drafts[entry['id']] = entry
    provenance = json.loads(BANK.with_name('provenance.json').read_text())
    if digest(BANK.read_bytes()) != provenance['sha256']:
        raise ValueError('Pinned complete draft bank changed')
    entries = [e for e in catalog['entries'] if not e.get('internal')]
    if set(drafts) != {e['id'] for e in entries} or len(entries) != 2114:
        raise ValueError('Full source-bound2114draft coverage required')
    helpers = load_legacy_helpers()
    original = helpers._checked(SOURCE / 'src/code/z_message.c', helpers.MESSAGE_SHA)
    base = (ROOT / 'private/base-us-10.z64').read_bytes()
    if digest(base) != 'c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506':
        raise ValueError('Original USA1.0 differs')
    metrics = helpers.legacy.derive_name_metrics(base, original)['metrics']
    lines = helpers.lines_for(entries, drafts)
    output.mkdir(parents=True)
    fonts = {}
    for key, filename, pixels, gamma in (
        ('regular07', 'Vazirmatn-Regular.ttf', 12, 1.0),
    ):
        meta = compile_font_for_stream(ROOT / 'assets/fonts' / filename, output / key,
                                      lines, max_pixel_size=pixels, coverage_gamma=gamma)
        if meta['pixel_size'] != pixels:
            raise ValueError('Silent whole-font shrinking is forbidden')
        fonts[key] = {'metadata': meta, 'atlas': (output / key / 'glyphs.i4').read_bytes()}
    values, refused = [], []
    for entry in entries:
        failures = {}
        for key, font in fonts.items():
            meta = font['metadata']
            value, earlier = compile_profile(entry, drafts[entry['id']], meta, metrics, helpers)
            failures[key] = earlier
            if value is not None:
                value['font_key'] = key
                values.append((entry, value, failures))
                break
        else:
            refused.append({'id': entry['id'], 'reasons': failures})
    # Assign only actually referenced cells; equal pixels with different row
    # bearings are distinct even when their bitmaps happen to be identical.
    used = {key: set() for key in fonts}
    for _, value, _ in values:
        used[value['font_key']].update(r['glyph_index'] for r in value['records'] if r['type'] == 'glyph')
    cells, shifts, mapping, known, source_map = [], [], {}, {}, []
    for key, font in fonts.items():
        indexed = {g['index']: g for g in font['metadata']['glyphs']}
        for old in sorted(used[key]):
            glyph = indexed[old]
            cell = font['atlas'][old*128:(old+1)*128]
            shift = glyph.get('texture_shift_y', 0)
            if len(cell) != 128 or type(shift) is not int or not -16 <= shift <= 16:
                raise ValueError('Invalid cell or signed row bearing')
            identity = (cell, shift)
            if identity not in known:
                known[identity] = len(cells)
                cells.append(cell)
                shifts.append(shift)
            new = known[identity]
            mapping[(key, old)] = new
            source_map.append({'font_key': key, 'old_index': old, 'new_index': new,
                               'character': glyph['character'], 'advance': glyph['advance'],
                               'texture_shift_y': shift, 'cell_sha256': digest(cell)})
    # Ocarina clears decoded stock-cache cells after loading its header. Exact
    # original controller sprites therefore need immutable resident copies.
    icon_codes = sorted({r['stock_code'] for entry, value, _ in values
                         if 0x086D <= int(entry['id'], 16) <= 0x087C
                         for r in value['records'] if r['type'] == 'stock_icon'})
    stock_font = extract_dma_file(base, read_dma_table(base)[FONT_DMA_INDEX])
    icon_map = [0xFFFF] * 12
    for code in icon_codes:
        if not 0x9F <= code <= 0xAA:
            raise ValueError('Header icon outside pinned stock font')
        old = code - 0x20
        cell = stock_font[old*128:(old+1)*128]
        if len(cell) != 128:
            raise ValueError('Original stock icon is incomplete')
        identity = (cell, 0)
        if identity not in known:
            known[identity] = len(cells)
            cells.append(cell)
            shifts.append(0)
        icon_map[code - 0x9F] = known[identity]
    if len(cells) > 65536:
        raise ValueError('Atlas exceeds wire capacity')
    atlas = b''.join(cells)
    (output / 'glyphs.i4').write_bytes(atlas)
    for name, data in (('glyph-row-shifts.json', shifts), ('icon-glyph-map.json', icon_map),
                       ('glyph-source-map.json', source_map)):
        (output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    selected, choices = [], []
    for entry, value, failures in values:
        key = value['font_key']
        for record in value['records']:
            if record['type'] != 'glyph':
                continue
            old = record['glyph_index']
            new = mapping[(key, old)]
            original_cell = fonts[key]['atlas'][old*128:(old+1)*128]
            meta = fonts[key]['metadata']['glyphs'][old]
            if cells[new] != original_cell or shifts[new] != meta.get('texture_shift_y', 0):
                raise ValueError('Compaction changed actual pixels or recovered row')
            record['glyph_index'] = new
        wire = encode_stream(value['records'])
        if encode_stream(decode_stream(wire)) != wire:
            raise ValueError('Remapped wire does not roundtrip')
        value['data_hex'] = wire.hex()
        choices.extend(helpers.choice_metadata(entry['id'], value))
        (output / f"stream-{entry['id']}.json").write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n')
        selected.append({'id': entry['id'], 'profile': value['profile'], 'font_key': key,
                         'raw_length': len(wire), 'stream_sha256': digest(wire),
                         'source_sha256': entry['source_sha256'], 'report': value['report'],
                         'earlier_failures': failures})
    report = {'format': 'ootfa-font-choice-fit-v1', 'status': 'host-fit-only',
              'total': len(entries), 'selected': len(selected), 'refused': len(refused),
              'font_profiles': dict(Counter(e['font_key'] for e in selected)),
              'font_pixel_sizes': {k: v['metadata']['pixel_size'] for k, v in fonts.items()},
              'font_artifacts': {key: {name: digest((output/key/name).read_bytes())
                                      for name in ('font.json', 'glyphs.i4')} for key in fonts},
              'used_font_cells': {key: len(ids) for key, ids in used.items()},
              'glyph_count': len(cells), 'atlas_bytes': len(atlas), 'atlas_sha256': digest(atlas),
              'row_shift_range': [min(shifts), max(shifts)], 'row_shift_table_bytes': len(shifts),
              'resident_header_icons': icon_codes, 'source_map_sha256': digest((output/'glyph-source-map.json').read_bytes()),
              'icon_map_sha256': digest((output/'icon-glyph-map.json').read_bytes()),
              'pages': sum(len(e['report']['pages']) for e in selected), 'choice_pages': len(choices),
              'translation_inputs': {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in inputs},
              'layout_policy': {'path': str(LAYOUT_POLICY.relative_to(ROOT)), 'sha256': digest(LAYOUT_POLICY.read_bytes())},
              'selected_messages': selected, 'refused_messages': refused, 'choices': choices,
              'source_controls_preserved': True, 'exact_cell_and_bearing_remap_verified': True,
              'native_runtime_validated': False, 'human_approved': 0}
    (output / 'fit-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    summary = {k: v for k, v in report.items() if k not in ('selected_messages', 'choices')}
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    fit(parser.parse_args().output)
