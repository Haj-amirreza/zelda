#!/usr/bin/env python3
"""Build a fresh native12pxMedium ROM with pruned atlas and OCARINA icon fix.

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
import sys
import tempfile

from ootfa.checksum import verify_crc6105
from ootfa.rom import (CODE_DMA_INDEX, ENGLISH_DMA_INDEX, extract_dma_file,
                       extract_english_messages, parse_message_table, read_dma_table)
from ootfa.stream_v6 import decode_stream, encode_stream
from ootfa.messages import ICONS
from ootfa.rom_padding import trim_oot_rom_padding

from prepare import EXTRACTED_PATH, EXTRACTED_SHA, MESSAGE_SHA, ROOT, _checked, prepare
sys.path.append(str(ROOT / 'native/oot_v7'))
sys.path.append(str(ROOT / 'native/oot_v6a2'))
sys.path.append(str(ROOT / 'native/oot_v3'))
from boot_relocations import RelocationVerifier

SOURCE = ROOT / 'private/builds/restored-20261030/zelda-oot-reference'
TARGET = ROOT / 'private/builds/oot-v6a2-cluster-v7-v07font-20261104-a1'
OUTPUT = ROOT / 'private/ootfa-v10-v07font-20261104-a1-generated'
ROM = ROOT / 'private/ootfa-v10-v07font-20261104-a1.z64'
RECORD = ROOT / 'private/ootfa-v10-v07font-20261104-a1-build.json'
SELECTION = ROOT / 'private/ootfa-v10-v07font-20261104-a1-selection.json'
FIT_REPORT = ROOT / 'private/font-v07-exact-fit-20261104-d4/fit-report.json'
TRACKED_IDS = ROOT / 'native/oot_v10_v07_font/supported-ids.json'
CATALOG = ROOT / 'private/messages-catalog.json'
FIT_SHA = 'd89d59f857bbe8fab1f772ee6c935b59a52c884ce3144c4ed98883e4b62c5ef2'
IDS_SHA = 'b54f4efb7f2c6a87ce8841fbf82f54ef1689823869b6cf8c3b59f7c2fe6a179c'
EXPECTED_IDS = 2112
SOURCE_REVISION = '14759abf9abb4295de142cdc1452998630ea70fb'
MAKEFILE_SHA = '41497f8d5c3c0b11d944582e4f3e3fc7e7cd11988b28b788aeeafddfa9f21b6f'
TEXTURES = ROOT / 'private/ui-font/sample-20261030-raqm'
EXPECTED_ROMS = {
    'private/ootfa-v9-fontchoice-20261104-a2.z64': 'e571025da03d88556732f9d32a8ad20e874dfccbe1ac23451c31679153b7447a',
    'private/ootfa-v8-fontquality-20261104-a1.z64': 'dd06804b7b59abd58bb6d8173882d11afbb5912ac6f33896d8c6a1b42756d5ec',
    'private/ootfa-v7-cluster-20261104-a3.z64': 'dab93bfda322f99bc3bad05e37db3a324ec99f6f10e6e304533db94d4a4a01d9',
    'private/ootfa-v6-sample-20261103-a2.z64': 'fec4c53b21698bf7fe2fc967defbbd0c1ee0b59383bfe667ac995bd430b3a9e2',
    'private/ootfa-v2-ui.z64': '355761875460d8ea59c2fd1d43f8b64e596e93e6d3fc31dfbeb46fea0d07dec6',
    'private/ootfa-v2-ui-raqm.z64': 'eea271f074a79b2ab5901d4ce6790fd0d542224f827538b58795ae3bd10df126',
    'private/ootfa-v3-sample-20261030.z64': '26090e79e419e5782604755fe652abc09895b35f5a3b2f922e3a2a2d0a6787f6',
    'private/ootfa-v4-sample-20261101.z64': 'b744f29da3a34a3532fb2787e9a95a31ea0fc42432731c34e6d404d7f6d2051b',
    'private/ootfa-v6-sample-20261102.z64': 'bf425db2d30e7e3b727a7830924f6afb57a97cb85e8c73ae0ff1fbf837bd4feb',
    'private/ootfa-v5-sample-20261101.z64': 'f4190961022cbd1e07f30b54d23a7bdbaa1b0ff857225d9052aefb8a714a7713',
    'private/base-us-10.z64': 'c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506',
    'private/base-pal-11.z64': '74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c',
    'private/ootfa-proof.z64': 'eb9bc7accd49c7214907b5774093d776b754fa58253fbcccc03627103406a23f',
    'private/ootfa-v2-name.z64': 'd2ff16eb875c66558d24fcd19f76450251df784986cf3ed7e52a838a915428f5',
}


def compact_rom_path() -> Path:
    return TARGET / 'build/ntsc-1.0/oot-ntsc-1.0-compact.z64'


def prepare_compact_rom(previous: dict | None = None) -> dict:
    """Keep the compressor output and publish a verified fresh prefix image."""
    padded = TARGET / 'build/ntsc-1.0/oot-ntsc-1.0-compressed.z64'
    actual_sha = sha(padded)
    if previous and actual_sha != previous['source_sha256']:
        raise ValueError('Previously verified padded build ROM changed')
    data, proof = trim_oot_rom_padding(padded.read_bytes(), expected_sha256=actual_sha)
    destination = compact_rom_path()
    if destination.exists() or destination.is_symlink():
        if destination.is_symlink() or sha(destination) != proof['target_sha256']:
            raise FileExistsError('Refusing to overwrite an existing different compact ROM')
    else:
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix='.compact-', delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
                os.link(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
    if previous and proof != previous:
        raise ValueError('Saved trim proof differs from reproducible prefix verification')
    return proof


def source_controls_from_records(records: list[dict]) -> list[dict]:
    result = []
    for token in records:
        if token['type'] == 'stock_icon':
            result.append({'type':'icon', 'name':ICONS[token['stock_code']]})
        elif token['type'] not in {'glyph','anchor','padding'}:
            result.append(token)
    return result


def ui_adapter():
    import importlib.util
    path = ROOT / 'native/ui_adapter_raqm/build_raqm.py'
    spec = importlib.util.spec_from_file_location('ootfa_v6_sample_raqm_adapter', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install_ui() -> list[dict]:
    adapter = ui_adapter()
    inventory = adapter.core.pristine_inventory(TARGET)
    plan = adapter.installation_plan(TEXTURES, sha(TEXTURES / 'manifest.json'), inventory)
    if len(plan) != 34:
        raise ValueError('Expected exactly34 safe reconstructed UI labels')
    adapter.core.TARGET = TARGET
    adapter.core.install(plan)
    return plan


def verify_ui(plan: list[dict], extras_plan: dict | None = None) -> dict:
    adapter = ui_adapter()
    rom = compact_rom_path().read_bytes()
    dma = read_dma_table(rom)
    linker = (TARGET / 'build/ntsc-1.0/oot-ntsc-1.0.map').read_text()
    match = re.search(r'0x([0-9a-fA-F]+)\s+_title_staticSegmentRomStart(?:\s|$)',linker)
    if match is None:
        raise ValueError('Missing title_static linker symbol')
    index = next(i for i,e in enumerate(dma) if e.vrom_start == int(match[1],16))
    base = (ROOT / 'private/base-us-10.z64').read_bytes()
    original = extract_dma_file(base,read_dma_table(base)[index])
    for entry in plan:
        relative = Path(entry['target_png']).relative_to('extracted/ntsc-1.0')
        converted = TARGET / 'build/ntsc-1.0' / relative.with_suffix('.inc.c')
        if adapter.core.inc_bytes(converted) != Path(entry['binary_path']).read_bytes():
            raise ValueError('Stock PNG conversion differs from exported IA bytes: ' + entry['id'])
    textures = adapter.core.verify_title_data(extract_dma_file(rom,dma[index]),original,plan)
    old_dma = read_dma_table(base)
    if len(dma) != len(old_dma):
        raise ValueError('Sample changed the number of DMA files')
    unrelated = []
    relocated = []
    extras_report = None
    exceptions = {2, CODE_DMA_INDEX, ENGLISH_DMA_INDEX, index}
    if extras_plan is not None:
        from extras import verify_all
        extras_report = verify_all(rom, base, ROOT / 'private/ootfa-v5-sample-20261101.z64', TARGET, extras_plan)
        exceptions.update(extras_report['justified_changed_dma_indices'])
    segments = {}
    for start, name in re.findall(r'0x([0-9a-fA-F]+)\s+_([A-Za-z0-9_]+)SegmentRomStart(?:\s|$)', linker):
        segments.setdefault(int(start, 16), []).append(name)
    verifier = RelocationVerifier(SOURCE, TARGET)
    try:
        for i, (entry, previous) in enumerate(zip(dma, old_dma)):
            if i in exceptions:
                continue
            if entry.is_syms != previous.is_syms:
                raise ValueError('Sample changed a DMA file kind: ' + str(i))
            if entry.is_syms:
                continue
            actual_data, original_data = extract_dma_file(rom, entry), extract_dma_file(base, previous)
            if i == 0:
                actual_data = actual_data[:0x10] + original_data[0x10:0x18] + actual_data[0x18:]
            if actual_data == original_data:
                unrelated.append(i)
            else:
                names = [name for name in segments.get(entry.vrom_start, [])
                         if '..' + name in verifier.new.by_name
                         and verifier.new.by_name['..' + name][1] != 8
                         and verifier.new.by_name['..' + name][5] == len(actual_data)]
                if len(names) != 1:
                    raise ValueError('Changed DMA file has no unique emitted ELF section: ' + str(i))
                proof = verifier.verify('..' + names[0], original_data, actual_data)
                relocated.append({'dma_index': i, **proof})
    finally:
        verifier.close()
    result={'format':'ootfa-v6-ui-rom-readback-v1','labels':len(textures),
            'expanded_ui_title_name_readback': extras_report,
            'all_exported_ia_bytes_match':True,'unselected_title_static_bytes_identical':True,
            'title_static_dma_index':index,'stock_converter_outputs_match':True,'textures':textures,
            'unrelated_dma_byte_identical': unrelated,
            'linked_relocation_proofs': relocated,
            'explicit_changed_dma_indices': sorted(exceptions), 'header_crc_words_excluded': True}
    save(ROOT/'private/ootfa-v10-v07font-20261104-a1-ui-readback.json',result)
    return {**{k:v for k,v in result.items() if k not in {'textures','unrelated_dma_byte_identical','linked_relocation_proofs'}},
            'unrelated_dma_byte_identical_count': len(unrelated),
            'linked_segments_verified': len(relocated), 'all_linked_changes_proven': True}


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
    if EXPECTED_IDS <= 0 or IDS_SHA.startswith('pending') or FIT_SHA.startswith('pending'):
        raise ValueError('Pin the final full-corpus fit before generating or building v6')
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
    if not FIT_REPORT.is_file():
        raise ValueError('Regenerate the exact pinned cluster fit before building')
    if FIT_REPORT.exists():
        if sha(FIT_REPORT) != FIT_SHA:
            raise ValueError('Fit report differs from the explicitly selected checkpoint')
        report = json.loads(FIT_REPORT.read_text(encoding='utf-8'))
        reported = [result['id'] for result in report['selected_messages']]
        if reported != ids:
            raise ValueError('Private fit report and tracked ID selection disagree')
    return ids


def translation_files() -> list[Path]:
    pins = json.loads((ROOT / 'native/oot_v10_v07_font/fit-pins.json').read_text())
    if pins['fit_report_sha256'] != FIT_SHA or pins['id_sha256'] != IDS_SHA:
        raise ValueError('New build constants differ from independently pinned cluster fit')
    files = [ROOT / name for name in pins['translations']]
    if len(files) != 6 or any(sha(path) != pins['translations'][str(path.relative_to(ROOT))] for path in files):
        raise ValueError('Pinned bank/fit revisions differ')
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
    revision = subprocess.check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', '-C', str(SOURCE), 'status', '--porcelain', '--untracked-files=no'], text=True)
    if revision != SOURCE_REVISION or dirty:
        raise ValueError('Pristine source must be clean and at the pinned upstream revision')
    _checked(SOURCE / 'Makefile', MAKEFILE_SHA)
    protected = [ROOT / name for name in EXPECTED_ROMS]
    protected += [SOURCE / 'src/code/z_message.c', SOURCE / EXTRACTED_PATH, SOURCE / 'Makefile',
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
    inputs = [ROOT / 'scripts/font_choice_profile.py', ROOT / 'src/ootfa/glyph_raster_v5.py', ROOT / 'src/ootfa/font_profile_v4.py',
              ROOT / 'private/ootfa-v5-sample-20261101-generated/font-compact/font.json',
              ROOT / 'private/ootfa-v5-sample-20261101-generated/font-compact/glyphs.i4',
              ROOT / 'translations/font-choice-20261104/layout-policy.json',
              ROOT / 'native/oot_v10_v07_font/fit-pins.json', ROOT / 'scripts/fit_font_v07_exact.py',
              ROOT / 'src/ootfa/font_profile_v07_exact.py', ROOT / 'assets/fonts/Vazirmatn-Regular.ttf', ROOT / 'scripts/fit_cluster_bank.py',
              ROOT / 'src/ootfa/shaping_v3.py', ROOT / 'src/ootfa/font_profile_v3.py',
              ROOT / 'src/ootfa/stream_v6.py', ROOT / 'native/oot_v6a2/prepare.py',
              ROOT / 'translations/cluster-bank-20261103/provenance.json', *files, *[p for folder in ('native/persian_name_v2', 'native/title_fa_v2', 'native/ui_textures_v2')
                       for p in (ROOT / folder).iterdir() if p.suffix in {'.py', '.inc', '.h'} and not p.name.startswith('test_')],
              ROOT / 'src/ootfa/shaping_v2.py', ROOT / 'src/ootfa/font_profile_v2.py',
              ROOT / 'src/ootfa/numeric_runs.py', ROOT / 'src/ootfa/player_name.py',
              ROOT / 'src/ootfa/ui_textures_v2.py', ROOT / 'native/oot_v7/extras.py', TRACKED_IDS, CATALOG, ROOT / 'native/oot_v10_v07_font/prepare.py',
              ROOT / 'native/oot_v10_v07_font/ootfa_v9_runtime.inc', ROOT / 'src/ootfa/stream_v4.py', ROOT / 'src/ootfa/stream.py',
              ROOT / 'native/oot_v6a2/name_metrics.py', ROOT / 'native/oot_v10_v07_font/build.py',
              ROOT / 'native/oot_v3/boot_relocations.py',
              ROOT / 'native/oot_v3/prepare.py', ROOT / 'native/oot_v3/name_metrics.py',
              ROOT / 'src/ootfa/ui_font.py', ROOT / 'src/ootfa/ui_font_raqm.py',
              ROOT / 'native/ui_adapter_raqm/build_raqm.py',
              ROOT / 'native/ui_adapter/build.py', TEXTURES / 'manifest.json',
              TEXTURES / 'fit-report.json', ROOT / 'translations/fa/ui-labels.json',
              ROOT / 'native/ui_adapter/pristine-assets.json',
              ROOT / 'src/ootfa/font.py', ROOT / 'src/ootfa/text.py', ROOT / 'src/ootfa/rom_padding.py',
              ROOT / 'assets/fonts/Vazirmatn-Regular.ttf']
    return {'format': 'ootfa-supported-build-snapshot-v9-fontchoice',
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
    TARGET.parent.mkdir(parents=True, exist_ok=True)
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
    # The restored host library used -march=native on a different CPU. Build
    # only the fresh clone's converter with portable x86-64; pristine is intact.
    converter = TARGET / 'tools/assets/n64texconv/libn64texconv.so'
    before = sha(converter)
    command = ['make', '-C', str(converter.parent), '-B', '-j4',
               'BUILD_DIR=build-portable-v7', 'ARCHFLAGS=-march=x86-64', 'libn64texconv.so', 'libn64texconv.a']
    log = ROOT / 'private/ootfa-v10-v07font-20261104-a1-portable-converter.log'
    with log.open('wb') as stream:
        subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True)
        for tool in ('build_from_png', 'build_jfif'):
            subprocess.run(['make','-C',str(TARGET/'tools/assets'/tool),'-B'],
                           stdout=stream, stderr=subprocess.STDOUT, check=True)
    return {'regular_files_checked': regular, 'symlinks_preserved': symbolic,
            'regular_files_have_distinct_inodes': True, 'copy_method': 'shutil.copytree/copy2',
            'portable_converter': {'before_sha256': before, 'after_sha256': sha(converter),
                                   'argv': command, 'log': str(log.relative_to(ROOT)),
                                   'pristine_library_unchanged': sha(SOURCE / converter.relative_to(TARGET)) == before}}


def generated_snapshot(plan: list[dict], extras_plan: dict | None = None) -> dict:
    """Freeze the actual generated and installed build inputs, not only their recipe."""
    paths = list(OUTPUT.rglob('*'))
    if not paths:
        raise ValueError('Generated output is absent or empty')
    paths = [path for path in paths if path.is_file() or path.is_symlink()]
    counterparts = {
        'src/code/z_message.c': 'z_message.c',
        'src/code/ootfa_v9_data.inc': 'ootfa_v9_data.inc',
        'src/code/ootfa_v9_runtime.inc': 'ootfa_v9_runtime.inc',
        str(EXTRACTED_PATH): 'message_data.h',
    }
    for installed, generated in counterparts.items():
        target, output = TARGET / installed, OUTPUT / generated
        if target.is_symlink() or output.is_symlink() or sha(target) != sha(output):
            raise ValueError('Installed input differs from generated output: ' + installed)
    paths += [TARGET / 'Makefile', TARGET / 'tools/assets/n64texconv/libn64texconv.so',
              TARGET / 'tools/assets/n64texconv/libn64texconv.a',
              TARGET / 'tools/assets/build_from_png/build_from_png', TARGET / 'tools/assets/build_jfif/build_jfif', TARGET / 'src/code/z_message.c',
              TARGET / 'src/code/ootfa_v9_data.inc', TARGET / 'src/code/ootfa_v9_runtime.inc',
              TARGET / EXTRACTED_PATH]
    for entry in plan:
        target = TARGET / entry['target_png']
        if not target.resolve().is_relative_to(TARGET.resolve()):
            raise ValueError('Installed texture escapes the independent build tree')
        if sha(target) != entry['png_sha256'] or sha(Path(entry['png_path'])) != entry['png_sha256']:
            raise ValueError('Installed PNG differs from its reviewed installation plan: ' + entry['id'])
        if sha(Path(entry['binary_path'])) != entry['binary_sha256']:
            raise ValueError('Generated IA differs from its reviewed installation plan: ' + entry['id'])
        paths += [target, Path(entry['png_path']), Path(entry['binary_path'])]
    result = {}
    for path in sorted(set(paths)):
        if path.is_symlink() or not path.is_file():
            raise ValueError('Generated/installed input must be a regular non-symlink file: ' + str(path))
        result[str(path)] = sha(path)
    if extras_plan is not None:
        from extras import check_frozen_inputs
        check_frozen_inputs(extras_plan)
        for name, digest in extras_plan['frozen_inputs'].items():
            if name in result and result[name] != digest:
                raise ValueError('Conflicting frozen extras input: ' + name)
            result[name] = digest
    return {'format': 'ootfa-v9-fontchoice-generated-installed-snapshot-v1', 'files': result}


def check_generated_snapshot(expected: dict) -> None:
    if expected.get('format') != 'ootfa-v9-fontchoice-generated-installed-snapshot-v1' or not expected.get('files'):
        raise ValueError('Missing generated/installed input snapshot; regenerate in a fresh destination')
    changed = [name for name, digest in expected['files'].items()
               if Path(name).is_symlink() or not Path(name).is_file() or sha(Path(name)) != digest]
    output_files = {str(path) for path in OUTPUT.rglob('*') if path.is_file() or path.is_symlink()}
    expected_output = {name for name in expected['files'] if Path(name).is_relative_to(OUTPUT)}
    changed += sorted(output_files.symmetric_difference(expected_output))
    if changed:
        raise ValueError('Generated/installed build inputs changed: ' + ', '.join(sorted(set(changed))))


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
        from prepare import layout_tokens
        expected_tokens, reflow = layout_tokens(catalog[entry['id']])
        if entry.get('declared_reflow') != reflow:
            raise ValueError('Declared source reflow differs from the pinned policy: ' + entry['id'])
        source_controls = [token for token in expected_tokens
                           if token['type'] not in {'text', 'padding'}]
        compiled_controls = source_controls_from_records(records)
        if source_controls != compiled_controls:
            raise ValueError(f"Generated stream altered the source controls: {entry['id']}")
        raw_total += len(wire)
        pages += entry['report']['pages']
    return {'messages': len(entries), 'pages': len(pages), 'glyph_count': manifest['glyph_count'],
            'atlas_bytes': manifest['atlas_bytes'], 'total_raw_message_bytes': raw_total,
            'max_raw_message_bytes': max(entry['raw_length'] for entry in entries),
            'max_decoded_page_upper_bound': max(page['decoded_bytes_upper_bound'] for page in pages),
            'max_stock_texture_page_upper_bound': max(page['stock_texture_slots_upper_bound'] for page in pages),
            'all_source_control_skeletons_preserved': not any(e.get('declared_reflow') for e in entries),
            'all_non_whitespace_controls_and_page_boundaries_preserved': True,
            'declared_blank_line_reflow_ids': [e['id'] for e in entries if e.get('declared_reflow')],
            'runtime_sha256': sha(OUTPUT / 'ootfa_v9_runtime.inc'),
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
    built_path = compact_rom_path()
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
    native_data = verify_native_data(code)
    bank = extract_dma_file(rom, dma[ENGLISH_DMA_INDEX])
    entries = parse_message_table(code, bank, table_offset)
    actual = {entry['id']: bytes.fromhex(entry['data_hex']) for entry in entries}
    original_rom = (ROOT / 'private/base-us-10.z64').read_bytes()
    original_dma = read_dma_table(original_rom)
    original = {entry['id']: bytes.fromhex(entry['data_hex'])
                for entry in extract_english_messages(original_rom)}
    other_text_assets = []
    font_extension = None
    for name in ('jpn_message_data_static', 'staff_message_data_static', 'nes_font_static',
                 'message_static', 'message_texture_static'):
        start = address('_' + name + 'SegmentRomStart')
        index = next(i for i, entry in enumerate(dma) if entry.vrom_start == start)
        data = extract_dma_file(rom, dma[index])
        original_data = extract_dma_file(original_rom, original_dma[index])
        if name == 'nes_font_static':
            from extras import (NAME_DIRECTORY, NAME_ATLAS_SHA, FONT_PREFIX_BYTES, FONT_BANK_SHA)
            pixels = (NAME_DIRECTORY / 'atlas.i4').read_bytes()
            if (len(original_data) != FONT_PREFIX_BYTES or dma[index].rom_end != 0 or
                    data != original_data + pixels or
                    hashlib.sha256(pixels).hexdigest() != NAME_ATLAS_SHA or
                    hashlib.sha256(data).hexdigest() != FONT_BANK_SHA):
                raise ValueError('Lazy name font bank differs from exact original prefix + pinned atlas')
            font_extension = {'segment': name, 'dma_index': index, 'uncompressed': True,
                              'original_prefix_bytes': len(original_data),
                              'original_prefix_byte_identical': True, 'atlas_bytes': len(pixels),
                              'atlas_sha256': NAME_ATLAS_SHA, 'bank_sha256': FONT_BANK_SHA,
                              'no_extra_padding': True}
            continue
        if data != original_data:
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
            if (actual_wire != expected or len(data) > 8192 or
                    len(data) < len(expected) or len(data) > len(expected) + 15):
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
    readback_path = ROOT / 'private/ootfa-v10-v07font-20261104-a1-readback.json'
    save(readback_path, {'format': 'ootfa-all-selected-streams-rom-readback-v1',
                         'selected_id_sha256': IDS_SHA, 'messages': readbacks})
    return {'target_path': str(ROM.relative_to(ROOT)), 'target_bytes': len(rom),
            'target_sha256': hashlib.sha256(rom).hexdigest(), 'target_md5': hashlib.md5(rom).hexdigest(),
            'header_crc': [f'{value:08X}' for value in struct.unpack_from('>II', rom, 0x10)],
            'recomputed_crc6105_matches_header': True,
            'native_data_readback': native_data,
            'message_bank_validation': {'messages': len(entries), 'selected_messages_matched': len(readbacks),
                                       'selected_messages_differing_from_original': sum(r['differs_from_original'] for r in readbacks),
                                       'unselected_messages_byte_identical': identical_unselected,
                                       'internal_final_padding_only_change': final_padding,
                                       'relocated_table_offset': table_offset, 'english_dma_bytes': len(bank),
                                       'max_selected_dma_message_bytes': max(r['dma_message_bytes'] for r in readbacks),
                                       'other_text_assets_unchanged': other_text_assets,
                                       'stock_font_prefix_and_lazy_name_extension': font_extension,
                                       'detailed_readback': str(readback_path.relative_to(ROOT)),
                                       'detailed_readback_sha256': sha(readback_path)}}


def verify_native_data(code: bytes) -> dict:
    """Read back atlas and bounds/choice metadata as exact generated byte arrays.

    IDO's local static names are absent from the ELF symbol table. Require one
    unique occurrence of each complete table inside the actual code DMA.
    """
    manifest = json.loads((OUTPUT / 'manifest.json').read_text())
    metrics = json.loads((OUTPUT / 'stock-name-metrics.json').read_text())
    atlas = (OUTPUT / 'glyphs.i4').read_bytes()
    from prepare import legacy
    messages = b''.join(struct.pack('>HHBB', int(e['id'], 16), e['raw_length'],
                                    e['style'], e['icon_offset']) for e in manifest['messages'])
    choices = b''.join(struct.pack('>HHBB3Bx', int(e['id'], 16), e['raw_start'], e['count'], e['x'],
                                   *(e['y']+[0]*(3-e['count']))) for e in manifest['choices'])
    if not choices:
        choices = struct.pack('>HHBB3Bx', 0xFFFF, 0, 0, 0, 0, 0, 0)
    tables = {
        'messages': messages, 'choices': choices, 'atlas': atlas,
        'glyph_row_shifts': bytes((value & 255) for value in json.loads((OUTPUT / 'glyph-row-shifts.json').read_text())),
        'resident_header_icon_map': b''.join(struct.pack('>H',value) for value in json.loads((OUTPUT/'icon-glyph-map.json').read_text())),
        'glyph_ink': bytes(v for i in range(0, len(atlas), 128) for v in legacy.i4_bounds(atlas[i:i+128])),
        'stock_name_ink': bytes(v for row in metrics['metrics'] for v in row['ink_bbox']),
        'stock_name_allowed': bytes(int(chr(c) in legacy.NAME_CHARACTERS) for c in range(32, 127)),
    }
    result = []
    for name, data in tables.items():
        start = code.find(data)
        if not data or start < 0 or code.find(data, start+1) >= 0:
            raise ValueError('Actual ROM native table does not match uniquely: ' + name)
        result.append({'table': name, 'code_dma_offset': start, 'bytes': len(data),
                       'sha256': hashlib.sha256(data).hexdigest(), 'matches_generated': True})
    return {'all_generated_native_tables_match': True, 'choice_pages': len(manifest['choices']), 'tables': result}


def run(stage: str, tree: Path = TARGET) -> dict:
    global TARGET
    TARGET = tree.resolve()
    for protected in (SOURCE.resolve(), (ROOT / 'private/builds/oot-v3-sample-20261030').resolve(),
                      (ROOT / 'private/builds/oot-v4-sample-20261101').resolve(),
                      (ROOT / 'private/builds/oot-v5-sample-20261101').resolve(),
                      (ROOT / 'private/builds/oot-v6-sample-20261102').resolve(),
                      (ROOT / 'private/builds/oot-v6a2-sample-20261103').resolve(),
                      Path('/tmp/zelda-oot-persian'), Path('/tmp/zelda-oot-v2')):
        if TARGET == protected or protected in TARGET.parents or TARGET in protected.parents:
            raise ValueError('Build tree overlaps a protected original or observed tree')
    if stage in {'build', 'verify'} and not RECORD.is_file():
        raise ValueError('Generate a fresh sample before build/verify; no build record exists')
    ids = selected_ids()
    files = translation_files()
    current_snapshot = snapshot(files)
    if RECORD.exists():
        record = json.loads(RECORD.read_text())
        if record.get('selected_id_sha256') != IDS_SHA:
            raise ValueError('Existing build record belongs to another selected ID set')
        if record.get('build_tree') != str(TARGET):
            raise ValueError('Existing checkpoint uses another build tree; pass its exact --tree path')
        allowed = {
            'generate': {'planned-not-generated', 'cloned-not-generated'},
            'build': {'generated-not-built', 'building-with-original-ido-flags',
                      'compiled-awaiting-compression', 'compressed-awaiting-full-bank-readback',
                      'built-all-selected-streams-verified-awaiting-gameplay'},
            'verify': {'compressed-awaiting-full-bank-readback',
                       'built-all-selected-streams-verified-awaiting-gameplay'},
        }
        if stage in allowed and record.get('status') not in allowed[stage]:
            raise ValueError('Build stage is not valid for the saved status: ' + str(record.get('status')))
        if stage in {'build', 'verify'}:
            check_generated_snapshot(record.get('generated_snapshot', {}))
        check_snapshot(record['immutable_snapshot'], files)
        if record['immutable_snapshot'].get('format') != 'ootfa-supported-build-snapshot-v9-fontchoice':
            record['snapshot_schema_upgrade'] = {
                'reason': 'Tracked selected IDs permit reconstruction without private fit report; prior mod source trees protected when present',
                'previous_snapshot_sha256': hashlib.sha256(json.dumps(record['immutable_snapshot'], sort_keys=True).encode()).hexdigest(),
                'existing_hashes_checked_before_upgrade': True}
            record['immutable_snapshot'] = current_snapshot
            save(RECORD, record)
    else:
        record = {'format': 'ootfa-supported-native-v9-fontchoice-build-v1', 'status': 'planned-not-generated',
                  'complete_translation': False, 'source_revision': '14759abf9abb4295de142cdc1452998630ea70fb',
                  'source_tree': str(SOURCE), 'build_tree': str(TARGET), 'generated_output': str(OUTPUT.relative_to(ROOT)),
                  'selected_ids': len(ids), 'selected_id_sha256': IDS_SHA,
                  'id_hash_encoding': 'uppercase message IDs in fit-report order, ASCII newline separators and terminal newline',
                  'fit_report_sha256': FIT_SHA, 'translation_files': [str(path.relative_to(ROOT)) for path in files],
                  'fit_report_present_at_start': FIT_REPORT.exists(),
                  'immutable_snapshot': current_snapshot, 'in_game_validated': False,
                  'actual_android_tested': False, 'actual_windows_tested': False}
        save(RECORD, record)
        save(SELECTION, {'format': 'ootfa-supported-native-v9-fontchoice-selection-v1', 'fit_report_sha256': FIT_SHA,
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
            prepare(SOURCE, CATALOG, files, OUTPUT, apply_to=TARGET)
            record['installation_plan'] = install_ui()
            from extras import install_all
            record['extras_plan'] = install_all(SOURCE, TARGET, OUTPUT / 'extras')
            record['generated'] = generated_summary(ids)
            record['generated_snapshot'] = generated_snapshot(record['installation_plan'], record['extras_plan'])
            check_snapshot(record['immutable_snapshot'], files)
            checkpoint('generated-not-built')
        if stage in {'all', 'build'}:
            check_generated_snapshot(record.get('generated_snapshot', {}))
            record['generated'] = generated_summary(ids)
            check_snapshot(record['immutable_snapshot'], files)
            checkpoint('building-with-original-ido-flags')
            make(False, ROOT / 'private/ootfa-v10-v07font-20261104-a1-build.log')
            checkpoint('compiled-awaiting-compression')
            make(True, ROOT / 'private/ootfa-v10-v07font-20261104-a1-compress.log')
            check_generated_snapshot(record['generated_snapshot'])
            checkpoint('compressed-awaiting-full-bank-readback')
        if stage in {'all', 'build', 'verify'}:
            check_generated_snapshot(record.get('generated_snapshot', {}))
            record['padding_trim'] = prepare_compact_rom(record.get('padding_trim'))
            record.update(verify_readback(ids))
            record['ui_readback'] = verify_ui(record['installation_plan'], record['extras_plan'])
            check_snapshot(record['immutable_snapshot'], files)
            check_generated_snapshot(record['generated_snapshot'])
            # Publish only after both message and UI checks pass. An interrupted
            # write leaves only a temporary file, never a partial sample ROM.
            built = compact_rom_path()
            if ROM.exists():
                if sha(ROM) != record['target_sha256']:
                    raise FileExistsError('Refusing to overwrite an existing distinct sample ROM')
            else:
                with tempfile.NamedTemporaryFile(dir=ROM.parent, prefix='.' + ROM.name, delete=False) as stream:
                    temporary = Path(stream.name)
                    try:
                        stream.write(built.read_bytes())
                        stream.flush()
                        os.fsync(stream.fileno())
                        os.link(temporary, ROM)
                    finally:
                        temporary.unlink(missing_ok=True)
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
    global SOURCE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE, help='Pinned pristine tree, preserved read-only')
    parser.add_argument('--stage', choices=('all', 'generate', 'build', 'verify'), default='all')
    parser.add_argument('--tree', type=Path, default=TARGET,
                        help='Fresh independent build-tree destination (durable private/builds path recommended)')
    args = parser.parse_args()
    SOURCE = args.source.resolve()
    print(json.dumps(run(args.stage, args.tree), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
