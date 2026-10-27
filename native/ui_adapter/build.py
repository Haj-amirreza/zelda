#!/usr/bin/env python3
"""Install reviewed simple UI textures into an independent supported-v2 tree.

Only the manifest's successful generated title_static labels are eligible. The
original game source, dialogue compiler/runtime, geometry and every other asset
remain unchanged. Detailed generated-asset evidence and ROMs stay private.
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
from xml.etree import ElementTree as ET

from PIL import Image

from ootfa.checksum import verify_crc6105
from ootfa.rom import ENGLISH_DMA_INDEX, extract_dma_file, read_dma_table
from ootfa.ui_font import pack_ia8, pack_ia16


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REVISION = '14759abf9abb4295de142cdc1452998630ea70fb'
SOURCE = Path('/tmp/zelda-oot-v2-supported')
TARGET = ROOT / 'private/builds/oot-v2-ui'
BULK_ROM = ROOT / 'private/ootfa-v2-supported.z64'
BULK_SHA = '5d3ed8e619d806a645f97725567a8ad40793a2f5d8cdeb28e3628d09cb983d7d'
RECORD = ROOT / 'private/ootfa-v2-ui-build.json'
ROM = ROOT / 'private/ootfa-v2-ui.z64'
READBACK = ROOT / 'private/ootfa-v2-ui-readback.json'
ASSETS = HERE / 'pristine-assets.json'
PROTECTED_ROMS = {
    'private/base-us-10.z64': 'c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506',
    'private/base-pal-11.z64': '74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c',
    'private/ootfa-proof.z64': 'eb9bc7accd49c7214907b5774093d776b754fa58253fbcccc03627103406a23f',
    'private/ootfa-v2-name.z64': 'd2ff16eb875c66558d24fcd19f76450251df784986cf3ed7e52a838a915428f5',
    'private/ootfa-v2-supported.z64': BULK_SHA,
}
SOURCE_PATHS = ('Makefile', 'src/code/z_message.c', 'src/code/ootfa_v2_runtime.inc',
                'src/code/ootfa_v2_data.inc', 'assets/text/message_data.h',
                'extracted/ntsc-1.0/text/message_data.h',
                'extracted/ntsc-1.0/assets/textures/title_static/title_static.c',
                'assets/xml/textures/title_static.xml', 'spec/spec')


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def save(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def checked_file(directory: Path, name: str, digest: str) -> Path:
    # Generated manifest paths are filenames, never directory traversal or links.
    if not isinstance(name, str) or Path(name).name != name or name in {'.', '..'}:
        raise ValueError('Manifest texture path must be a simple filename')
    path = directory / name
    if path.is_symlink() or not path.is_file() or sha(path) != digest:
        raise ValueError('Generated texture is absent, linked, or has the wrong hash: ' + name)
    return path


def pristine_inventory(tree: Path) -> dict:
    inventory = json.loads(ASSETS.read_text())
    if inventory.get('source_revision') != REVISION:
        raise ValueError('Pristine texture metadata belongs to another revision')
    xml_path = tree / inventory['xml_path']
    if sha(xml_path) != inventory['xml_sha256']:
        raise ValueError('title_static.xml differs from the pinned pristine revision')
    parsed = ET.fromstring(xml_path.read_bytes())
    files = parsed.findall('./File')
    if len(files) != 1 or files[0].attrib != {'Name': 'title_static', 'Segment': '1'}:
        raise ValueError('Unexpected title_static XML file or segment')
    textures = {node.attrib['Name']: node.attrib for node in files[0].findall('Texture')}
    expected = {entry['symbol']: entry for entry in inventory['entries']}
    if textures.keys() != expected.keys():
        raise ValueError('Pinned and parsed title_static texture identities differ')
    for name, entry in expected.items():
        node = textures[name]
        if (node['Format'], int(node['Width']), int(node['Height']), int(node['Offset'], 16)) != (
                entry['format'], entry['width'], entry['height'], entry['offset']):
            raise ValueError('Pristine title_static geometry differs: ' + name)
        original = tree / entry['png_path']
        if original.is_symlink() or sha(original) != entry['png_sha256']:
            raise ValueError('Original generated PNG differs: ' + name)
        with Image.open(original) as image:
            if image.format != 'PNG' or image.size != (entry['width'], entry['height']):
                raise ValueError('Original PNG dimensions differ: ' + name)
    return inventory


def installation_plan(directory: Path, manifest_sha: str, inventory: dict) -> list[dict]:
    if sha(directory / 'manifest.json') != manifest_sha:
        raise ValueError('UI manifest differs from the explicit selected checkpoint')
    manifest = json.loads((directory / 'manifest.json').read_text())
    if (manifest.get('format'), manifest.get('source_revision')) != ('ootfa-ui-textures-v1', REVISION):
        raise ValueError('Expected a version-bound generated UI manifest')
    if manifest.get('policy') not in {'ootfa-simple-ui-text-v1', 'ootfa-simple-ui-text-v2'}:
        raise ValueError('Unsupported simple UI policy')
    report_path = checked_file(directory, 'fit-report.json', manifest['fit_report_sha256'])
    report = json.loads(report_path.read_text())
    if (report.get('format'), report.get('policy'), report.get('catalog_sha256')) != (
            'ootfa-ui-fit-report-v1', manifest['policy'], manifest['catalog_sha256']):
        raise ValueError('Manifest and fit report identity differ')
    generated = [entry['id'] for entry in report['entries'] if entry['status'] == 'generated']
    entries = manifest['entries']
    if (not entries or len(generated) != len(set(generated)) or
            [entry['id'] for entry in entries] != generated or
            manifest['summary']['generated'] != len(entries)):
        raise ValueError('Manifest must contain exactly the successful generated fit-report labels')
    originals = {entry['symbol']: entry for entry in inventory['entries']}
    # Use the generator's explicit reviewed identity/geometry allowlist, never
    # infer safety from an ENG substring or a caller-supplied manifest alone.
    from ootfa.ui_font import _SIMPLE
    plan = []
    symbols = set()
    for entry in entries:
        label = entry['id']
        refs = [ref for ref in entry['source_refs'] if ref['path'].endswith('.xml')]
        if len(refs) != 1 or refs[0]['path'] != inventory['xml_path'] or refs[0].get('asset_file') != 'title_static':
            raise ValueError('Generated label must reference one title_static XML texture: ' + label)
        symbol = refs[0]['symbol']
        original = originals.get(symbol)
        render = entry['render']
        identity = (symbol, render['width'], render['height'], render['format'])
        if original is None or _SIMPLE.get(label) != identity or symbol in symbols:
            raise ValueError('Unknown, duplicate, or unreviewed plain-text asset: ' + label)
        symbols.add(symbol)
        if (original['width'], original['height'], original['format']) != identity[1:]:
            raise ValueError('Generated texture geometry differs from original: ' + label)
        if render['format'] not in {'ia8', 'ia16'} or entry['png'].get('decoded_from_binary') is not True:
            raise ValueError('Expected decoded IA8/IA16 PNG texture: ' + label)
        binary = checked_file(directory, entry['binary']['path'], entry['binary']['sha256'])
        png = checked_file(directory, entry['png']['path'], entry['png']['sha256'])
        expected_length = render['width'] * render['height'] * (2 if render['format'] == 'ia16' else 1)
        if binary.stat().st_size != expected_length or entry['binary']['bytes'] != expected_length:
            raise ValueError('Generated IA texture byte count differs: ' + label)
        with Image.open(png) as image:
            if image.format != 'PNG' or image.size != (render['width'], render['height']):
                raise ValueError('Generated PNG dimensions differ: ' + label)
            reencoded = pack_ia8(image) if render['format'] == 'ia8' else pack_ia16(image)
        if reencoded != binary.read_bytes():
            raise ValueError('Generated PNG does not reproduce the exported IA bytes: ' + label)
        plan.append({'id': label, 'symbol': symbol, 'format': render['format'],
                     'width': render['width'], 'height': render['height'], 'offset': original['offset'],
                     'bytes': expected_length, 'original_png_sha256': original['png_sha256'],
                     'png_path': str(png), 'png_sha256': entry['png']['sha256'],
                     'binary_path': str(binary), 'binary_sha256': entry['binary']['sha256'],
                     'target_png': original['png_path']})
    return plan


def snapshot(directory: Path) -> dict:
    revision = subprocess.check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != REVISION:
        raise ValueError('Supported source tree is not at the pinned upstream revision')
    if sha(SOURCE / 'build/ntsc-1.0/oot-ntsc-1.0-compressed.z64') != BULK_SHA:
        raise ValueError('Supported source-tree ROM differs from the protected bulk checkpoint')
    protected = {}
    for name, expected in PROTECTED_ROMS.items():
        path = ROOT / name
        actual = sha(path)
        if actual != expected:
            raise ValueError('Protected original or previous ROM changed: ' + name)
        protected[str(path)] = actual
    for name in SOURCE_PATHS:
        protected[str(SOURCE / name)] = sha(SOURCE / name)
    for name in ('build/ntsc-1.0/oot-ntsc-1.0.z64', 'build/ntsc-1.0/oot-ntsc-1.0-compressed.z64'):
        protected[str(SOURCE / name)] = sha(SOURCE / name)
    inventory = pristine_inventory(SOURCE)
    for entry in inventory['entries']:
        protected[str(SOURCE / entry['png_path'])] = entry['png_sha256']
    inputs = [ASSETS, HERE / 'build.py', ROOT / 'src/ootfa/ui_font.py', directory / 'manifest.json',
              directory / 'fit-report.json']
    return {'protected_files': protected, 'input_files': {str(path): sha(path) for path in inputs}}


def check_snapshot(expected: dict, directory: Path) -> None:
    if snapshot(directory) != expected:
        raise ValueError('Protected source/ROM or selected UI input changed during the build')


def clone_independently() -> dict:
    if TARGET.exists() or TARGET.is_symlink():
        raise FileExistsError('Target exists; never overwrite or merge an existing build tree')
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SOURCE, TARGET, symlinks=True, copy_function=shutil.copy2)
    count = 0
    links = 0
    for original in SOURCE.rglob('*'):
        relative = original.relative_to(SOURCE)
        copied = TARGET / relative
        if original.is_symlink():
            if not copied.is_symlink() or os.readlink(original) != os.readlink(copied):
                raise ValueError('Cloned symlink changed: ' + str(relative))
            links += 1
        elif original.is_file():
            before, after = original.stat(), copied.stat()
            if (before.st_dev, before.st_ino) == (after.st_dev, after.st_ino) or before.st_size != after.st_size:
                raise ValueError('Clone shares an inode or changes a file size: ' + str(relative))
            count += 1
    return {'method': 'shutil.copytree/copy2', 'regular_files_checked': count,
            'symlinks_preserved': links, 'regular_files_have_distinct_inodes': True}


def install(plan: list[dict]) -> None:
    pristine_inventory(TARGET)
    for entry in plan:
        target = TARGET / entry['target_png']
        if target.is_symlink() or sha(target) != entry['original_png_sha256']:
            raise ValueError('Target PNG differs from the pristine expected source: ' + entry['symbol'])
    for entry in plan:
        # copyfile makes the PNG newer than the cloned *.inc.c dependency. The
        # normal make PNG rule must regenerate it; no custom conversion bypass.
        shutil.copyfile(entry['png_path'], TARGET / entry['target_png'])
    # Remove only stale generated outputs belonging to changed textures. Their
    # stock converter rules and recorded dependencies reconstruct them normally.
    for entry in plan:
        relative = Path(entry['target_png']).relative_to('extracted/ntsc-1.0')
        output = TARGET / 'build/ntsc-1.0' / relative.with_suffix('.inc.c')
        if output.exists():
            output.unlink()


def verify_installed_sources(plan: list[dict], immutable: dict) -> None:
    for name in SOURCE_PATHS:
        if sha(TARGET / name) != immutable['protected_files'][str(SOURCE / name)]:
            raise ValueError('Combined build changed source/runtime/bank metadata: ' + name)
    installed = {entry['symbol']: entry for entry in plan}
    for entry in json.loads(ASSETS.read_text())['entries']:
        expected = installed.get(entry['symbol'], {}).get('png_sha256', entry['png_sha256'])
        if sha(TARGET / entry['png_path']) != expected:
            raise ValueError('Combined build has an unexpected texture: ' + entry['symbol'])


def make(compress: bool, log: Path) -> None:
    arguments = ['make', '-C', str(TARGET)]
    if compress:
        arguments.append('compress')
    arguments += ['VERSION=ntsc-1.0', 'REGION=US', 'COMPARE=0', 'N_THREADS=4', '-j4']
    command = ('source ' + shlex.quote(str(ROOT / 'private/toolchain/activate.sh')) + '\n' + shlex.join(arguments))
    with log.open('wb') as stream:
        subprocess.run(['bash', '-c', command], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)


def inc_bytes(path: Path) -> bytes:
    text = path.read_text()
    # The stock converter emits unadorned u64 literals, four per line. Reject
    # unexpected syntax rather than accepting a partial regex parse.
    words = re.findall(r'0x([0-9A-Fa-f]{16})', text)
    if not words or re.sub(r'0x[0-9A-Fa-f]{16}|[\s,]', '', text):
        raise ValueError('Unexpected build_from_png output syntax: ' + str(path))
    return b''.join(bytes.fromhex(word) for word in words)


def verify_title_data(actual: bytes, original: bytes, plan: list[dict]) -> list[dict]:
    if len(actual) != len(original):
        raise ValueError('title_static DMA file size changed')
    masked = bytearray(actual)
    used = set()
    records = []
    for entry in plan:
        start, count = entry['offset'], entry['bytes']
        end = start + count
        if start < 0 or end > len(actual) or any(i in used for i in range(start, end)):
            raise ValueError('UI texture range overlaps or exceeds title_static')
        expected = Path(entry['binary_path']).read_bytes()
        if len(expected) != count or hashlib.sha256(expected).hexdigest() != entry['binary_sha256']:
            raise ValueError('Exported IA texture changed before readback: ' + entry['id'])
        if actual[start:end] != expected:
            raise ValueError('Actual ROM texture does not match exported IA bytes: ' + entry['id'])
        used.update(range(start, end))
        masked[start:end] = original[start:end]
        records.append({'id': entry['id'], 'symbol': entry['symbol'], 'offset': start,
                        'bytes': count, 'sha256': entry['binary_sha256'], 'matches_exported_ia': True,
                        'differs_from_bulk': actual[start:end] != original[start:end]})
    if bytes(masked) != original:
        raise ValueError('Unselected bytes in title_static changed')
    return records


def verify(plan: list[dict]) -> dict:
    built = TARGET / 'build/ntsc-1.0/oot-ntsc-1.0-compressed.z64'
    rom = built.read_bytes()
    # The stock compressor updates the checksum. Independently verify that step.
    if not verify_crc6105(rom):
        raise ValueError('Stock compressed output has an invalid CIC6105 checksum')
    bulk = BULK_ROM.read_bytes()
    dma, old_dma = read_dma_table(rom), read_dma_table(bulk)
    if len(dma) != len(old_dma):
        raise ValueError('Combined build changed the DMA entry count')
    linker_map = (TARGET / 'build/ntsc-1.0/oot-ntsc-1.0.map').read_text()
    match = re.search(r'0x([0-9a-fA-F]+)\s+_title_staticSegmentRomStart(?:\s|$)', linker_map)
    if match is None:
        raise ValueError('title_static linker symbol is absent')
    start = int(match.group(1), 16)
    indices = [i for i, entry in enumerate(dma) if entry.vrom_start == start]
    if len(indices) != 1:
        raise ValueError('title_static linker address must identify one DMA file')
    index = indices[0]
    for entry in plan:
        relative = Path(entry['target_png']).relative_to('extracted/ntsc-1.0')
        path = TARGET / 'build/ntsc-1.0' / relative.with_suffix('.inc.c')
        if inc_bytes(path) != Path(entry['binary_path']).read_bytes():
            raise ValueError('Stock PNG conversion differs from exported IA bytes: ' + entry['id'])
    records = verify_title_data(extract_dma_file(rom, dma[index]), extract_dma_file(bulk, old_dma[index]), plan)
    identical = []
    bookkeeping = []
    for i, (entry, previous) in enumerate(zip(dma, old_dma)):
        if (entry.vrom_start, entry.vrom_end, entry.is_syms) != (
                previous.vrom_start, previous.vrom_end, previous.is_syms):
            raise ValueError('Combined build changed the virtual layout: DMA ' + str(i))
        if i == index:
            continue
        if i == 2:
            bookkeeping.append({'dma_index': i, 'reason': 'DMA physical-address table updated by stock compression'})
            continue
        data, before = extract_dma_file(rom, entry), extract_dma_file(bulk, previous)
        if i == 0:
            # The only allowed IPL3 segment differences are the two header CRCs.
            data = data[:0x10] + before[0x10:0x18] + data[0x18:]
            bookkeeping.append({'dma_index': i, 'reason': 'CIC6105 header words excluded; all other bytes compared'})
        if data != before:
            raise ValueError('A non-UI DMA file differs from the bulk checkpoint: ' + str(i))
        identical.append(i)
    bank = extract_dma_file(rom, dma[ENGLISH_DMA_INDEX])
    if bank != extract_dma_file(bulk, old_dma[ENGLISH_DMA_INDEX]):
        raise ValueError('Supported English dialogue bank changed')
    save(READBACK, {'format': 'ootfa-ui-rom-texture-readback-v1', 'title_static_dma_index': index,
                    'title_static_vrom_start': start, 'textures': records,
                    'unselected_title_static_bytes_identical': True,
                    'other_dma_files_byte_identical': identical, 'bookkeeping_exceptions': bookkeeping,
                    'english_bank_sha256': hashlib.sha256(bank).hexdigest(), 'english_bank_bytes': len(bank),
                    'english_bank_identical_to_1089_message_checkpoint': True})
    if ROM.exists() and ROM.read_bytes() != rom:
        raise FileExistsError('Refusing to overwrite an existing distinct combined UI ROM')
    ROM.write_bytes(rom)
    return {'target_path': str(ROM.relative_to(ROOT)), 'target_sha256': hashlib.sha256(rom).hexdigest(),
            'target_bytes': len(rom), 'recomputed_crc6105_matches_header': True,
            'header_crc': [f'{value:08X}' for value in struct.unpack_from('>II', rom, 0x10)],
            'installed_label_count': len(records), 'rom_readback_all_exported_ia_bytes_match': True,
            'unselected_title_static_bytes_identical': True,
            'non_ui_dma_files_identical_count': len(identical), 'english_message_bank_unchanged': True,
            'readback_path': str(READBACK.relative_to(ROOT)), 'readback_sha256': sha(READBACK)}


def run(stage: str, directory: Path, manifest_sha: str) -> dict:
    directory = directory.resolve()
    if not re.fullmatch('[0-9a-f]{64}', manifest_sha):
        raise ValueError('An explicit lowercase SHA256 for the selected UI manifest is required')
    inventory = pristine_inventory(SOURCE)
    plan = installation_plan(directory, manifest_sha, inventory)
    if RECORD.exists():
        record = json.loads(RECORD.read_text())
        if (record.get('build_tree'), record.get('manifest_path'), record.get('manifest_sha256')) != (
                str(TARGET), str(directory / 'manifest.json'), manifest_sha):
            raise ValueError('Existing UI build checkpoint uses other inputs or another tree')
        check_snapshot(record['immutable_snapshot'], directory)
    else:
        if TARGET.exists() or TARGET.is_symlink():
            raise FileExistsError('Target exists without a UI build checkpoint; refusing to reuse it')
        record = {'format': 'ootfa-combined-ui-native-v2-build-v1', 'source_revision': REVISION,
                  'status': 'planned-not-installed', 'build_tree': str(TARGET), 'source_tree': str(SOURCE),
                  'manifest_path': str(directory / 'manifest.json'), 'manifest_sha256': manifest_sha,
                  'bulk_rom_sha256': BULK_SHA, 'immutable_snapshot': snapshot(directory),
                  'installation_plan': plan, 'complete_translation': False, 'in_game_validated': False,
                  'actual_android_tested': False, 'actual_windows_tested': False}
        save(RECORD, record)

    def checkpoint(status: str) -> None:
        if 'last_error' in record:
            record.setdefault('resolved_errors', []).append(record.pop('last_error'))
        record['status'] = status
        record['updated_at_utc'] = datetime.now(timezone.utc).isoformat()
        save(RECORD, record)

    try:
        if stage in {'all', 'prepare'}:
            if record['status'] != 'planned-not-installed':
                raise ValueError('UI install checkpoint already exists; resume with --stage build or verify')
            record['independent_clone'] = clone_independently()
            checkpoint('independent-clone-awaiting-ui-install')
            install(plan)
            verify_installed_sources(plan, record['immutable_snapshot'])
            check_snapshot(record['immutable_snapshot'], directory)
            checkpoint('ui-png-installed-awaiting-stock-rebuild')
        if stage in {'all', 'build'}:
            verify_installed_sources(plan, record['immutable_snapshot'])
            check_snapshot(record['immutable_snapshot'], directory)
            checkpoint('building-with-original-ido-flags')
            make(False, ROOT / 'private/ootfa-v2-ui-build.log')
            checkpoint('compiled-awaiting-stock-compression')
            make(True, ROOT / 'private/ootfa-v2-ui-compress.log')
            checkpoint('compressed-awaiting-ui-readback')
        if stage in {'all', 'build', 'verify'}:
            verify_installed_sources(plan, record['immutable_snapshot'])
            record.update(verify(plan))
            check_snapshot(record['immutable_snapshot'], directory)
            record['protected_hashes_unchanged'] = True
            record['build_commands'] = ['make VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4',
                                        'make compress VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4']
            checkpoint('built-ui-and-dialogue-readback-verified-awaiting-gameplay')
    except Exception as error:
        record['last_error'] = {'type': type(error).__name__, 'message': str(error)}
        record['updated_at_utc'] = datetime.now(timezone.utc).isoformat()
        save(RECORD, record)
        raise
    return {key: value for key, value in record.items() if key not in {'immutable_snapshot', 'installation_plan'}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('all', 'prepare', 'build', 'verify'), default='all')
    parser.add_argument('--textures', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.stage, args.textures, args.manifest_sha256), indent=2))


if __name__ == '__main__':
    main()
