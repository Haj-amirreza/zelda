#!/usr/bin/env python3
"""Package the exact readback-verified cluster alpha as BPS and Persian guide.

This creates a patch-only packet. It never changes ROMs, build records or old
patches, and does not claim human language/device/full-playthrough acceptance.
"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts')]
from ootfa.bps import apply_patch, BpsError
from ootfa.checksum import verify_crc6105
from package_test_sample import check_flips

BUILD = 'ootfa-v10-v07font-20261104-a1'
TARGET_SHA = '4ebb9c8dd033d00c74814bb56d7fe1ecd0fbc17254ed0c2090230e7e8cb1ae46'
BASE_SHA = 'c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506'
VERSION = 'v0.8-alpha3'
TARGET_BYTES = 33882112


def digest(data):
    return hashlib.sha256(data).hexdigest()


def package():
    base = ROOT / 'private/base-us-10.z64'
    target = ROOT / f'private/{BUILD}.z64'
    record_path = ROOT / f'private/{BUILD}-build.json'
    record_bytes = record_path.read_bytes()
    record = json.loads(record_bytes)
    source, result = base.read_bytes(), target.read_bytes()
    if (digest(source) != BASE_SHA or len(source) != 33554432 or
            digest(result) != TARGET_SHA or len(result) != TARGET_BYTES or
            not verify_crc6105(result)):
        raise ValueError('The exact original/verified cluster ROM identity differs')
    if (record['status'] != 'built-all-selected-streams-verified-awaiting-gameplay' or
            record['target_sha256'] != TARGET_SHA or not record['protected_hashes_unchanged'] or
            record['generated']['messages'] != 2112 or record['generated']['pages'] != 3414 or
            record['message_bank_validation']['selected_messages_matched'] != 2112 or
            record['native_data_readback']['all_generated_native_tables_match'] is not True or
            record['ui_readback']['all_exported_ia_bytes_match'] is not True):
        raise ValueError('Actual ROM readback/build gates are not satisfied')
    row_tables = [t for t in record['native_data_readback']['tables'] if t['table'] == 'glyph_row_shifts']
    if len(row_tables) != 1 or row_tables[0]['bytes'] != 200 or not row_tables[0]['matches_generated']:
        raise ValueError('Native per-glyph row table was not read back')
    icon_tables = [t for t in record['native_data_readback']['tables'] if t['table'] == 'resident_header_icon_map']
    if len(icon_tables) != 1 or icon_tables[0]['bytes'] != 24 or not icon_tables[0]['matches_generated']:
        raise ValueError('Resident header icon map was not read back')
    guide = ROOT / 'docs/USER_TEST_V07_FONT_RESTORE_FA.md'
    readback_path = ROOT / record['message_bank_validation']['detailed_readback']
    if digest(readback_path.read_bytes()) != record['message_bank_validation']['detailed_readback_sha256']:
        raise ValueError('Detailed message readback changed')
    readbacks = json.loads(readback_path.read_text())['messages']
    if [e['id'] for e in readbacks if not e['differs_from_original']] != ['0x086F']:
        raise ValueError('Only source-proven textless OCARINA086F may match original')
    flips = ROOT / 'private/tools/flips-src/flips'
    tool = check_flips(flips)
    directory = ROOT / 'patches' / f'ootfa-cluster-{VERSION}'
    archive = directory.parent / (directory.name + '.zip')
    if directory.exists() or archive.exists():
        raise FileExistsError('An immutable patch packet already exists')
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.cluster-packet-', dir=directory.parent) as tmp:
        staged = Path(tmp) / 'packet'
        staged.mkdir()
        patch = staged / 'sample.bps'
        command = [str(flips), '--create', '--exact', '--bps', str(base), str(target), str(patch)]
        subprocess.run(command, check=True, capture_output=True)
        patch_bytes = patch.read_bytes()
        reconstructed = apply_patch(source, patch_bytes)
        if reconstructed != result or not verify_crc6105(reconstructed):
            raise ValueError('Independent BPS roundtrip did not reproduce the exact ROM')
        wrong = bytearray(source)
        wrong[0] ^= 1
        try:
            apply_patch(bytes(wrong), patch_bytes)
        except BpsError:
            pass
        else:
            raise ValueError('Wrong-base BPS input was not rejected')
        manifest = {'format': 'ootfa-font-quality-alpha-test-packet-v1', 'version': VERSION,
            'status': 'experimental-user-test-sample', 'complete_translation': False,
            'build_id': BUILD, 'base_region': 'USA NTSC1.0, normalized big-endian z64',
            'base_sha256': BASE_SHA, 'base_md5': '5bd1fe107bf8106b2ab6650abecd54d6',
            'base_bytes': len(source), 'target_sha256': TARGET_SHA, 'target_bytes': len(result),
            'patch_file': 'sample.bps', 'patch_bytes': len(patch_bytes), 'patch_sha256': digest(patch_bytes),
            'messages_readback': 2112, 'pages': 3414, 'choice_pages': 143,
            'refused_empty_background': ['0x0300', '0x088B'],
            'source_identical_textless_ocarina': ['0x086F'], 'human_approved_messages': 0,
            'font': 'VazirmatnRegular400:2112messages12px;gamma1.0;exact-v07-shared-cells-and-metrics',
            'glyphs': 200, 'atlas_bytes': 25600, 'row_shift_table_bytes': 200,
            'regular12_messages': 2112, 'small_font_fallback_messages': 0, 'resident_header_icon_map_bytes': 24,
            'crc6105_verified': True, 'bps_roundtrip_exact': True, 'wrong_base_rejected': True,
            'actual_android_tested': False, 'actual_windows_tested': False,
            'full_playthrough_tested': False, 'new_emulator_runs_this_stage': 0,
            'targeted_dimension_cases': 125, 'zelda_face_fz_fix_proven': False,
            'pal_supported_by_this_patch': False,
            'build_record_sha256': digest(record_bytes), 'flips': tool,
            'guide_file': 'راهنمای-فارسی.md', 'guide_sha256': digest(guide.read_bytes())}
        (staged / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        (staged / 'راهنمای-فارسی.md').write_bytes(guide.read_bytes())
        if base.read_bytes() != source or target.read_bytes() != result or record_path.read_bytes() != record_bytes:
            raise ValueError('Protected input changed while packaging')
        staged.rename(directory)
    payload = ('sample.bps', 'manifest.json', 'راهنمای-فارسی.md')
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
        for name in payload:
            zipped.writestr(name, (directory / name).read_bytes())
    with zipfile.ZipFile(archive) as zipped:
        if sorted(zipped.namelist()) != sorted(payload) or zipped.testzip() is not None:
            raise ValueError('Patch-only packet failed ZIP validation')
        for name in payload:
            if zipped.read(name) != (directory / name).read_bytes():
                raise ValueError('Packet file differs after ZIP readback')
    receipt = {'packet': str(archive.relative_to(ROOT)), 'bytes': archive.stat().st_size,
               'sha256': digest(archive.read_bytes()), 'patch_sha256': digest(patch_bytes),
               'bps_roundtrip_exact': True, 'zip_members_verified': True, 'contains_rom': False}
    (ROOT / f'private/{BUILD}-package.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    package()
