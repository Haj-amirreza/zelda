#!/usr/bin/env python3
"""Build a separate ROM from exactly the 1089 pinned successful v2 fit results.

The observed NAME/v1 ROMs and their source trees remain immutable. All extracted
game data, generated streams, ROMs and detailed readback evidence stay private.
Stages are durable and can be resumed with --stage build or --stage verify.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess

from ootfa.checksum import verify_crc6105
from ootfa.rom import (CODE_DMA_INDEX, ENGLISH_DMA_INDEX, extract_dma_file,
                       extract_english_messages, parse_message_table, read_dma_table)
from ootfa.stream import decode_stream, encode_stream

from prepare import EXTRACTED_PATH, EXTRACTED_SHA, MESSAGE_SHA, ROOT, _checked, prepare

SOURCE = Path('/tmp/zelda-oot-reference')
TARGET = Path('/tmp/zelda-oot-v2-supported')
OUTPUT = ROOT / 'private/ootfa-v2-supported-generated'
ROM = ROOT / 'private/ootfa-v2-supported.z64'
RECORD = ROOT / 'private/ootfa-v2-supported-build.json'
SELECTION = ROOT / 'private/ootfa-v2-supported-selection.json'
FIT_REPORT = ROOT / 'private/native-stream-v2/corpus-fit/preserve-newlines.json'
TRACKED_IDS = ROOT / 'native/oot_v2/supported-ids.json'
CATALOG = ROOT / 'private/messages-catalog.json'
FIT_SHA = '10f998510b86fe1a4994fbdcb55ca6118c3003765633be0b2e6095cc76810fc9'
IDS_SHA = 'aa42a0fc4e2bcfeb18399fe5bd0c1b4c88a8ba9395d52913521b309b82699d58'
EXPECTED_IDS = 1089
EXPECTED_ROMS = {
    'private/base-us-10.z64': 'c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506',
    'private/base-pal-11.z64': '74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c',
    'private/ootfa-proof.z64': 'eb9bc7accd49c7214907b5774093d776b754fa58253fbcccc03627103406a23f',
    'private/ootfa-v2-name.z64': 'd2ff16eb875c66558d24fcd19f76450251df784986cf3ed7e52a838a915428f5',
}


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def save(path: Path, value: dict) -> None:
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def selected_ids() -> list[str]:
    tracked = json.loads(TRACKED_IDS.read_text(encoding='utf-8'))
    if (tracked.get('format') != 'ootfa-supported-message-id-selection-v1' or
            tracked.get('count') != EXPECTED_IDS or tracked.get('id_sha256') != IDS_SHA):
        raise ValueError('Tracked ID selection metadata differs from the pinned checkpoint')
    ids = tracked['ids']
    if (len(ids) != EXPECTED_IDS or len(set(ids)) != EXPECTED_IDS or
            any(re.fullmatch(r'0x[0-9A-F]{4}', text_id) is None for text_id in ids)):
        raise ValueError('Successful ID selection has an unexpected count, duplicate or format')
    if hashlib.sha256(('\n'.join(ids) + '\n').encode('ascii')).hexdigest() != IDS_SHA:
        raise ValueError('Ordered successful ID selection differs from the pinned checkpoint')
    if FIT_REPORT.exists():
        if sha(FIT_REPORT) != FIT_SHA:
            raise ValueError('Fit report differs from the explicitly selected checkpoint')
        report = json.loads(FIT_REPORT.read_text(encoding='utf-8'))
        reported = [result['message_id'] for result in report['results']
                    if result['status'] == 'compiled-not-game-validated']
        if reported != ids:
            raise ValueError('Private fit report and tracked ID selection disagree')
    return ids


def translation_files() -> list[Path]:
    files = []
    for path in sorted((ROOT / 'translations/fa').glob('*.json')):
        if json.loads(path.read_text(encoding='utf-8')).get('format') == 'ootfa-translation-segments-v1':
            files.append(path)
    if len(files) != 9:
        raise ValueError(f'Expected exactly nine message-draft files, found {len(files)}')
    return files


def optional_snapshot(paths: list[Path]) -> dict:
    return {str(path): {'present': path.is_file(), 'sha256': sha(path) if path.is_file() else None}
            for path in paths}


def check_optional(expected: dict, actual: dict) -> None:
    for path, previous in expected.items():
        current = actual.get(path, {'present': False, 'sha256': None})
        if previous['present'] and current['present'] and previous['sha256'] != current['sha256']:
            raise ValueError('Existing optional protected source changed: ' + path)


def snapshot(files: list[Path]) -> dict:
    protected = [ROOT / name for name in EXPECTED_ROMS]
    protected += [SOURCE / 'src/code/z_message.c', SOURCE / EXTRACTED_PATH,
                  SOURCE / 'build/ntsc-1.0/oot-ntsc-1.0.z64',
                  SOURCE / 'build/ntsc-1.0/oot-ntsc-1.0-compressed.z64']
    optional = [Path('/tmp/zelda-oot-persian/src/code/z_message.c'),
                Path('/tmp/zelda-oot-v2/src/code/z_message.c'),
                Path('/tmp/zelda-oot-v2/src/code/ootfa_v2_runtime.inc'),
                Path('/tmp/zelda-oot-v2/src/code/ootfa_v2_data.inc')]
    for name, digest in EXPECTED_ROMS.items():
        if sha(ROOT / name) != digest:
            raise ValueError(f'Protected original/observed ROM hash mismatch: {name}')
    _checked(SOURCE / 'src/code/z_message.c', MESSAGE_SHA)
    _checked(SOURCE / EXTRACTED_PATH, EXTRACTED_SHA)
    inputs = [*files, TRACKED_IDS, CATALOG, ROOT / 'native/oot_v2/prepare.py',
              ROOT / 'native/oot_v2/ootfa_v2_runtime.inc', ROOT / 'src/ootfa/stream.py',
              ROOT / 'src/ootfa/font.py', ROOT / 'src/ootfa/text.py',
              ROOT / 'assets/fonts/Vazirmatn-Regular.ttf']
    return {'format': 'ootfa-supported-build-snapshot-v2',
            'protected_files': {str(path): sha(path) for path in protected},
            'optional_protected_files': optional_snapshot(optional),
            'input_files': {str(path): sha(path) for path in inputs}}


def check_snapshot(expected: dict, files: list[Path]) -> None:
    actual = snapshot(files)
    changed = []
    for group in ('protected_files', 'input_files'):
        previous = expected[group]
        # Upgrade the first build's snapshot without changing any existing
        # source/input hash. The report is now optional because the tracked ID
        # file has exactly its independently pinned selection hash.
        for path, digest in previous.items():
            if group == 'protected_files' and path in actual['optional_protected_files']:
                current = actual['optional_protected_files'][path]
                if current['present'] and current['sha256'] != digest:
                    changed.append(path)
            elif group == 'input_files' and path == str(FIT_REPORT):
                if FIT_REPORT.exists() and sha(FIT_REPORT) != digest:
                    changed.append(path)
            elif actual[group].get(path) != digest:
                changed.append(path)
        for path in actual[group]:
            if path not in previous and not (group == 'input_files' and path == str(TRACKED_IDS)):
                changed.append(path)
    if changed:
        raise ValueError('Protected files or build inputs changed: ' + ', '.join(changed))
    check_optional(expected.get('optional_protected_files', {}), actual['optional_protected_files'])


def clone_independently() -> dict:
    # copy2 copies file contents; no copytree hardlink function is used. Preserve
    # normal toolchain symlinks but verify every regular file has a new inode.
    shutil.copytree(SOURCE, TARGET, symlinks=True, copy_function=shutil.copy2)
    regular = 0
    symbolic = 0
    for path in SOURCE.rglob('*'):
        relative = path.relative_to(SOURCE)
        other = TARGET / relative
        if path.is_symlink():
            symbolic += 1
            if not other.is_symlink() or os.readlink(path) != os.readlink(other):
                raise ValueError(f'Clone changed a symbolic link: {relative}')
        elif path.is_file():
            original_stat = path.stat()
            copied_stat = other.stat()
            if ((original_stat.st_dev, original_stat.st_ino) == (copied_stat.st_dev, copied_stat.st_ino) or
                    original_stat.st_size != copied_stat.st_size):
                raise ValueError(f'Clone shares an inode or has the wrong size: {relative}')
            regular += 1
    return {'regular_files_checked': regular, 'symlinks_preserved': symbolic,
            'regular_files_have_distinct_inodes': True, 'copy_method': 'shutil.copytree/copy2'}


def no_padding(data: bytes) -> bytes:
    return encode_stream([record for record in decode_stream(data) if record['type'] != 'padding'])


def generated_summary(ids: list[str]) -> dict:
    manifest = json.loads((OUTPUT / 'manifest.json').read_text())
    entries = manifest['messages']
    if [entry['id'] for entry in entries] != ids:
        raise ValueError('Generated native message table differs from the exact selected ID list')
    catalog = {entry['id']: entry for entry in json.loads(CATALOG.read_text())['entries']}
    raw_total = 0
    pages = []
    for entry in entries:
        data = json.loads((OUTPUT / f"stream-{entry['id']}.json").read_text())
        records = decode_stream(bytes.fromhex(data['data_hex']))
        wire = encode_stream([record for record in records if record['type'] != 'padding'])
        if len(wire) != entry['raw_length'] or hashlib.sha256(wire).hexdigest() != entry['stream_sha256']:
            raise ValueError(f"Generated stream length/hash differs from manifest: {entry['id']}")
        source_controls = [token for token in catalog[entry['id']]['source_tokens']
                           if token['type'] not in {'text', 'padding'}]
        compiled_controls = [token for token in records if token['type'] not in {'glyph', 'anchor', 'padding'}]
        if source_controls != compiled_controls:
            raise ValueError(f"Generated stream altered the source controls: {entry['id']}")
        raw_total += len(wire)
        pages += entry['report']['pages']
    return {'messages': len(entries), 'pages': len(pages), 'glyph_count': manifest['glyph_count'],
            'atlas_bytes': manifest['atlas_bytes'], 'total_raw_message_bytes': raw_total,
            'max_raw_message_bytes': max(entry['raw_length'] for entry in entries),
            'max_decoded_page_upper_bound': max(page['decoded_bytes_upper_bound'] for page in pages),
            'max_stock_texture_page_upper_bound': max(page['stock_texture_slots_upper_bound'] for page in pages),
            'all_source_control_skeletons_preserved': True,
            'runtime_sha256': sha(OUTPUT / 'ootfa_v2_runtime.inc'),
            'manifest_sha256': sha(OUTPUT / 'manifest.json')}


def make(compress: bool, log: Path) -> None:
    arguments = ['make', '-C', str(TARGET)]
    if compress:
        arguments.append('compress')
    arguments += ['VERSION=ntsc-1.0', 'REGION=US', 'COMPARE=0', 'N_THREADS=4', '-j4']
    command = ('source ' + shlex.quote(str(ROOT / 'private/toolchain/activate.sh')) + '\n' +
               shlex.join(arguments))
    with log.open('wb') as stream:
        subprocess.run(['bash', '-c', command], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)


def verify_readback(ids: list[str]) -> dict:
    built_path = TARGET / 'build/ntsc-1.0/oot-ntsc-1.0-compressed.z64'
    rom = built_path.read_bytes()
    if not verify_crc6105(rom):
        raise ValueError('Recomputed CIC6105 checksum does not match the built ROM header')
    linker_map = (TARGET / 'build/ntsc-1.0/oot-ntsc-1.0.map').read_text()

    def address(name: str) -> int:
        match = re.search(r'0x([0-9a-fA-F]+)\s+' + re.escape(name) + r'(?:\s|$)', linker_map)
        if match is None:
            raise ValueError(f'Relocated linker symbol is absent: {name}')
        return int(match.group(1), 16)

    table_offset = address('sNesMessageEntryTable') - address('_codeSegmentStart')
    dma = read_dma_table(rom)
    code = extract_dma_file(rom, dma[CODE_DMA_INDEX])
    bank = extract_dma_file(rom, dma[ENGLISH_DMA_INDEX])
    entries = parse_message_table(code, bank, table_offset)
    actual = {entry['id']: bytes.fromhex(entry['data_hex']) for entry in entries}
    original_rom = (ROOT / 'private/base-us-10.z64').read_bytes()
    original_dma = read_dma_table(original_rom)
    original = {entry['id']: bytes.fromhex(entry['data_hex'])
                for entry in extract_english_messages(original_rom)}
    other_text_assets = []
    for name in ('jpn_message_data_static', 'staff_message_data_static', 'nes_font_static',
                 'message_static', 'message_texture_static'):
        start = address('_' + name + 'SegmentRomStart')
        index = next(i for i, entry in enumerate(dma) if entry.vrom_start == start)
        data = extract_dma_file(rom, dma[index])
        if data != extract_dma_file(original_rom, original_dma[index]):
            raise ValueError('An unmodified original text/font asset changed: ' + name)
        other_text_assets.append({'segment': name, 'dma_index': index, 'bytes': len(data),
                                  'sha256': hashlib.sha256(data).hexdigest(), 'byte_identical_to_original': True})
    if actual.keys() != original.keys():
        raise ValueError('Rebuilt message table changed the available message IDs')
    selected = set(ids)
    readbacks = []
    identical_unselected = 0
    final_padding = None
    for text_id, data in actual.items():
        if text_id in selected:
            compiled = json.loads((OUTPUT / f'stream-{text_id}.json').read_text())
            expected = no_padding(bytes.fromhex(compiled['data_hex']))
            actual_wire = no_padding(data)
            if actual_wire != expected or len(data) > 1280:
                raise ValueError(f'Actual ROM stream differs from generated output or exceeds msgBuf: {text_id}')
            readbacks.append({'id': text_id, 'wire_bytes': len(actual_wire), 'dma_message_bytes': len(data),
                              'wire_sha256': hashlib.sha256(actual_wire).hexdigest(), 'matches_generated': True,
                              'differs_from_original': data != original[text_id]})
        elif data == original[text_id]:
            identical_unselected += 1
        elif (text_id == '0xFFFD' and no_padding(data) == no_padding(original[text_id]) == b'\x02' and
              not any(data[1:]) and not any(original[text_id][1:])):
            final_padding = {'id': text_id, 'original_zero_padding': len(original[text_id]) - 1,
                             'rebuilt_zero_padding': len(data) - 1}
        else:
            raise ValueError(f'Unselected message changed: {text_id}')
    if len(readbacks) != EXPECTED_IDS:
        raise ValueError('Not every selected message was found and verified in the ROM')
    readback_path = ROOT / 'private/ootfa-v2-supported-readback.json'
    save(readback_path, {'format': 'ootfa-all-selected-streams-rom-readback-v1',
                         'selected_id_sha256': IDS_SHA, 'messages': readbacks})
    if ROM.exists() and ROM.read_bytes() != rom:
        raise FileExistsError('Refusing to overwrite an existing distinct supported-build ROM')
    ROM.write_bytes(rom)
    return {'target_path': str(ROM.relative_to(ROOT)), 'target_bytes': len(rom),
            'target_sha256': hashlib.sha256(rom).hexdigest(), 'target_md5': hashlib.md5(rom).hexdigest(),
            'header_crc': [f'{value:08X}' for value in struct.unpack_from('>II', rom, 0x10)],
            'recomputed_crc6105_matches_header': True,
            'message_bank_validation': {'messages': len(entries), 'selected_messages_matched': len(readbacks),
                                       'selected_messages_differing_from_original': sum(r['differs_from_original'] for r in readbacks),
                                       'unselected_messages_byte_identical': identical_unselected,
                                       'internal_final_padding_only_change': final_padding,
                                       'relocated_table_offset': table_offset, 'english_dma_bytes': len(bank),
                                       'max_selected_dma_message_bytes': max(r['dma_message_bytes'] for r in readbacks),
                                       'other_text_assets_unchanged': other_text_assets,
                                       'detailed_readback': str(readback_path.relative_to(ROOT)),
                                       'detailed_readback_sha256': sha(readback_path)}}


def run(stage: str, tree: Path = TARGET) -> dict:
    global TARGET
    TARGET = tree.resolve()
    for protected in (SOURCE.resolve(), Path('/tmp/zelda-oot-persian'), Path('/tmp/zelda-oot-v2')):
        if TARGET == protected or protected in TARGET.parents or TARGET in protected.parents:
            raise ValueError('Build tree overlaps a protected original or observed tree')
    ids = selected_ids()
    files = translation_files()
    current_snapshot = snapshot(files)
    if RECORD.exists():
        record = json.loads(RECORD.read_text())
        if record.get('selected_id_sha256') != IDS_SHA:
            raise ValueError('Existing build record belongs to another selected ID set')
        if record.get('build_tree') != str(TARGET):
            raise ValueError('Existing checkpoint uses another build tree; pass its exact --tree path')
        check_snapshot(record['immutable_snapshot'], files)
        if record['immutable_snapshot'].get('format') != 'ootfa-supported-build-snapshot-v2':
            record['snapshot_schema_upgrade'] = {
                'reason': 'Tracked selected IDs permit reconstruction without private fit report; prior mod source trees protected when present',
                'previous_snapshot_sha256': hashlib.sha256(json.dumps(record['immutable_snapshot'], sort_keys=True).encode()).hexdigest(),
                'existing_hashes_checked_before_upgrade': True}
            record['immutable_snapshot'] = current_snapshot
            save(RECORD, record)
    else:
        record = {'format': 'ootfa-supported-native-v2-build-v1', 'status': 'planned-not-generated',
                  'complete_translation': False, 'source_revision': '14759abf9abb4295de142cdc1452998630ea70fb',
                  'source_tree': str(SOURCE), 'build_tree': str(TARGET), 'generated_output': str(OUTPUT.relative_to(ROOT)),
                  'selected_ids': len(ids), 'selected_id_sha256': IDS_SHA,
                  'id_hash_encoding': 'uppercase message IDs in fit-report order, ASCII newline separators and terminal newline',
                  'fit_report_sha256': FIT_SHA, 'translation_files': [str(path.relative_to(ROOT)) for path in files],
                  'fit_report_present_at_start': FIT_REPORT.exists(),
                  'immutable_snapshot': current_snapshot, 'in_game_validated': False,
                  'actual_android_tested': False, 'actual_windows_tested': False}
        save(RECORD, record)
        save(SELECTION, {'format': 'ootfa-supported-native-v2-selection-v1', 'fit_report_sha256': FIT_SHA,
                         'selected_id_sha256': IDS_SHA, 'ids': ids})

    def checkpoint(status: str) -> None:
        if 'last_error' in record:
            record.setdefault('resolved_errors', []).append(record.pop('last_error'))
        record['status'] = status
        record['updated_at_utc'] = datetime.now(timezone.utc).isoformat()
        save(RECORD, record)

    try:
        if stage in {'all', 'generate'}:
            if TARGET.exists():
                if record['status'] != 'cloned-not-generated':
                    raise FileExistsError('Separate target already exists; resume with --stage build or verify')
                _checked(TARGET / 'src/code/z_message.c', MESSAGE_SHA)
                _checked(TARGET / EXTRACTED_PATH, EXTRACTED_SHA)
            else:
                if OUTPUT.exists():
                    raise FileExistsError('Generated output exists without this build tree; refusing ambiguous reuse')
                record['independent_clone'] = clone_independently()
                checkpoint('cloned-not-generated')
            prepare(SOURCE, CATALOG, files, OUTPUT, ids, apply_to=TARGET)
            record['generated'] = generated_summary(ids)
            check_snapshot(record['immutable_snapshot'], files)
            checkpoint('generated-not-built')
        if stage in {'all', 'build'}:
            record['generated'] = generated_summary(ids)
            check_snapshot(record['immutable_snapshot'], files)
            checkpoint('building-with-original-ido-flags')
            make(False, ROOT / 'private/ootfa-v2-supported-build.log')
            checkpoint('compiled-awaiting-compression')
            make(True, ROOT / 'private/ootfa-v2-supported-compress.log')
            checkpoint('compressed-awaiting-full-bank-readback')
        if stage in {'all', 'build', 'verify'}:
            record.update(verify_readback(ids))
            check_snapshot(record['immutable_snapshot'], files)
            record['protected_hashes_unchanged'] = True
            record['optional_protected_sources_current'] = snapshot(files)['optional_protected_files']
            record['build_commands'] = ['make VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4',
                                        'make compress VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4']
            checkpoint('built-all-selected-streams-verified-awaiting-gameplay')
    except Exception as error:
        record['last_error'] = {'type': type(error).__name__, 'message': str(error)}
        save(RECORD, record)
        raise
    return {key: value for key, value in record.items() if key != 'immutable_snapshot'}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('all', 'generate', 'build', 'verify'), default='all')
    parser.add_argument('--tree', type=Path, default=TARGET,
                        help='Fresh independent build-tree destination (durable private/builds path recommended)')
    args = parser.parse_args()
    print(json.dumps(run(args.stage, args.tree), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
