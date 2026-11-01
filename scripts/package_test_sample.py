#!/usr/bin/env python3
"""Package an actually verified pinned sample as a patch-only private packet.

The ROM and base stay outside the packet and ZIP. This command never uploads,
publishes, edits a build record or claims Android/Windows compatibility.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from ootfa.bps import apply_patch
from ootfa.checksum import verify_crc6105

ROOT = Path(__file__).resolve().parents[1]
BASE_SHA = 'c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506'
BASE_MD5 = '5bd1fe107bf8106b2ab6650abecd54d6'
REVISION = '14759abf9abb4295de142cdc1452998630ea70fb'
IDS_SHA = '53a6d0566d1375c1afd02118ddc36325c876e7b4b3faf65f4946273274c5e91b'
SAMPLES = {
    IDS_SHA: {'messages': 1319, 'pages': 1706, 'remaining': 795, 'native': 'oot_v3',
              'target_bytes': 33554432},
    '152912a1b935c113ade6f6fdea3b6fe7d6b36543d714093736dffdd37711a094':
        {'messages': 1862, 'pages': 2958, 'remaining': 252, 'native': 'oot_v4',
         'target_bytes': 41943040},
    'e71034ef26fcf91dca1468c04fdbe941308f8f9920e5440d561290cf323ee55b':
        {'messages': 2057, 'pages': 3319, 'remaining': 57, 'native': 'oot_v5',
         'target_bytes': 33882112},
}
FLIPS_COMMIT = 'ff216a75df0987047a67d7923567dc4482ce07ac'
ROM_BYTES = 33554432
READY = 'built-all-selected-streams-verified-awaiting-gameplay'
PAYLOAD = ('sample.bps', 'manifest.json', 'BUILD_CARD_FA.md', 'USER_TEST_SAMPLE_FA.md', 'REPORT_TEMPLATE_FA.txt')


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('Expected a JSON object: ' + str(path))
    return value


def require_ready(record: dict) -> None:
    """Refuse fit/generate/build-in-progress evidence before touching the ROM/tool."""
    if record.get('status') != READY:
        raise ValueError('Sample has not passed build/readback: ' + str(record.get('status')))
    profile = SAMPLES.get(record.get('selected_id_sha256'))
    if profile is None:
        raise ValueError('Build identity is not one of the pinned sample selections')
    count = profile['messages']
    if (record.get('source_revision') != REVISION or record.get('complete_translation') is not False or
            record.get('selected_ids') != count or
            record.get('target_bytes') != profile['target_bytes'] or record.get('recomputed_crc6105_matches_header') is not True):
        raise ValueError('Build identity or CRC evidence differs from this limited sample')
    generated = record.get('generated', {})
    messages, ui = record.get('message_bank_validation', {}), record.get('ui_readback', {})
    if (generated.get('messages') != count or generated.get('pages') != profile['pages'] or
            messages.get('selected_messages_matched') != count or
            messages.get('selected_messages_differing_from_original') != count or
            ui.get('labels') != 34 or ui.get('all_exported_ia_bytes_match') is not True or
            ui.get('unselected_title_static_bytes_identical') is not True or
            ui.get('stock_converter_outputs_match') is not True):
        raise ValueError(f'Expected actual {count}-message and 34-label ROM readback, not a fit report')
    if record.get('protected_hashes_unchanged') is not True:
        raise ValueError('Protected original/output hashes were not verified')
    if profile['native'] == 'oot_v5':
        native = record.get('native_data_readback', {})
        trim = record.get('padding_trim', {})
        if native.get('all_generated_native_tables_match') is not True or native.get('choice_pages') != 138:
            raise ValueError('Expected actual native choice/atlas metadata ROM readback')
        if (trim.get('referenced_prefix_byte_identical') is not True or
                trim.get('crc6105_verified') is not True or
                trim.get('target_bytes') != profile['target_bytes'] or
                trim.get('target_sha256') != record.get('target_sha256')):
            raise ValueError('Expected a verified compact ROM prefix matching this target')


def private_file(relative: str) -> Path:
    path = ROOT / relative
    if path.is_symlink() or not path.resolve().is_relative_to((ROOT / 'private').resolve()) or not path.is_file():
        raise ValueError('Expected a regular private evidence file: ' + str(relative))
    return path


def checked_rom(path: Path, expected: str, expected_bytes: int = ROM_BYTES) -> bytes:
    if path.is_symlink() or path.stat().st_size != expected_bytes or sha(path) != expected:
        raise ValueError('ROM size/hash differs from the verified build: ' + str(path))
    data = path.read_bytes()
    if data[:4] != b'\x80\x37\x12\x40' or not verify_crc6105(data):
        raise ValueError('Expected a big-endian z64 ROM with a verified CIC6105 checksum')
    return data


def readback_evidence(record: dict, ui_path: Path) -> dict:
    profile = SAMPLES[record['selected_id_sha256']]
    messages = record['message_bank_validation']
    path = private_file(messages['detailed_readback'])
    if sha(path) != messages['detailed_readback_sha256']:
        raise ValueError('Detailed message readback differs from the build record')
    data = read_json(path)
    rows = data.get('messages', [])
    tracked = read_json(ROOT / 'native' / profile['native'] / 'supported-ids.json')
    if (data.get('selected_id_sha256') != record['selected_id_sha256'] or len(rows) != profile['messages'] or
            [r.get('id') for r in rows] != tracked.get('ids') or
            not all(r.get('matches_generated') is True for r in rows)):
        raise ValueError('Detailed message readback does not cover every selected ID')
    ui = read_json(ui_path)
    textures = ui.get('textures', [])
    plan = record.get('installation_plan', [])
    if (ui.get('labels') != 34 or len(textures) != 34 or len(plan) != 34 or
            not all(r.get('matches_exported_ia') is True for r in textures) or
            [(r.get('id'), r.get('sha256')) for r in textures] !=
            [(r.get('id'), r.get('binary_sha256')) for r in plan]):
        raise ValueError('Detailed UI readback does not match the 34 installed textures')
    return {'message_readback_sha256': sha(path), 'ui_readback_sha256': sha(ui_path),
            'all_selected_ids': [r['id'] for r in rows], 'installed_label_ids': [r['id'] for r in textures]}


def check_flips(binary: Path) -> dict:
    provenance = read_json(ROOT / 'private/tools/flips-provenance.json')
    if (binary.is_symlink() or provenance.get('commit') != FLIPS_COMMIT or
            provenance.get('upstream') != 'https://github.com/Alcaro/Flips' or
            sha(binary) != provenance.get('binary_sha256')):
        raise ValueError('Flips binary or pinned provenance differs from the verified tool')
    revision = subprocess.check_output(['git', '-C', str(binary.parent), 'rev-parse', 'HEAD'], text=True).strip()
    clean = subprocess.run(['git', '-C', str(binary.parent), 'diff', '--quiet', 'HEAD'], check=False).returncode == 0
    if revision != FLIPS_COMMIT or not clean:
        raise ValueError('Flips checkout is not the clean pinned upstream source')
    return {'upstream': provenance['upstream'], 'commit': revision, 'binary_sha256': sha(binary),
            'license': provenance['license'], 'command': 'flips --create --exact --bps BASE TARGET sample.bps'}


def observation_summary(path: Path | None, target_sha: str) -> dict:
    if path is None:
        return {'linux_scoped_observation': 'not supplied', 'actual_android_tested': False,
                'actual_windows_tested': False, 'all_messages_game_tested': False}
    observation = read_json(path)
    if observation.get('rom_sha256') != target_sha:
        raise ValueError('Observation belongs to another ROM')
    # Include only explicit, credential-free scope; do not export private paths,
    # screenshots, saves, command environments or arbitrary evidence text.
    result = {key: observation[key] for key in
              ('scope', 'scoped_persian_observed', 'observed_in_game_ids', 'observed_ui_labels')
              if key in observation}
    result.update(actual_android_tested=False, actual_windows_tested=False, all_messages_game_tested=False)
    return result


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def portable_archive(directory: Path) -> dict:
    """Explicit allowlist: extra private logs, headers or ROMs never enter ZIP."""
    archive = directory / 'test-packet.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for name in PAYLOAD:
            path = directory / name
            if path.is_symlink() or not path.is_file():
                raise ValueError('Missing regular packet payload: ' + name)
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            output.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(archive) as saved:
        if tuple(saved.namelist()) != PAYLOAD or saved.testzip() is not None:
            raise ValueError('Packet ZIP did not preserve the explicit patch-only payload')
    return {'path': archive.name, 'bytes': archive.stat().st_size, 'sha256': sha(archive), 'members': list(PAYLOAD)}


def package(record_path: Path, build_id: str, output: Path, *, base: Path,
            flips: Path, guide: Path, ui_readback: Path, observation: Path | None = None) -> dict:
    record_path, output, base, flips, guide, ui_readback = (
        path.absolute() for path in (record_path, output, base, flips, guide, ui_readback))
    observation = observation.absolute() if observation is not None else None
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', build_id):
        raise ValueError('Use a short ASCII build ID without directories')
    if output.exists() or output.is_symlink():
        raise FileExistsError('Choose a new packet directory; existing packets are immutable')
    if not output.resolve().is_relative_to((ROOT / 'private/user-test-packets').resolve()):
        raise ValueError('Test packets must be created below private/user-test-packets')
    record = read_json(record_path)
    require_ready(record)
    profile = SAMPLES[record['selected_id_sha256']]
    target = private_file(record['target_path'])
    source = checked_rom(base, BASE_SHA)
    target_data = checked_rom(target, record['target_sha256'], profile['target_bytes'])
    readbacks = readback_evidence(record, ui_readback)
    tool = check_flips(flips)
    observation_data = observation_summary(observation, record['target_sha256'])
    guide_data = guide.read_bytes()
    card_text = guide_data.decode('utf-8').split('## آماده‌کردن ROM از پچ', 1)[0]
    if any(marker in card_text for marker in ('در انتظار ساخت', 'در انتظار ثبت')):
        raise ValueError('Complete the actual build card in the user guide before packaging')
    before = {'base': sha(base), 'target': sha(target), 'build_record': sha(record_path)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.ootfa-test-packet-', dir=output.parent) as temporary:
        staged = Path(temporary) / 'packet'
        staged.mkdir()
        patch = staged / 'sample.bps'
        command = [str(flips), '--create', '--exact', '--bps', str(base), str(target), str(patch)]
        # Keep the tool log outside the portable archive. It may contain local paths.
        with (staged / 'flips.log').open('wb') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        reconstructed = apply_patch(source, patch.read_bytes())
        if reconstructed != target_data or not verify_crc6105(reconstructed):
            raise ValueError('Independent BPS application did not reproduce the verified ROM')
        after = {'base': sha(base), 'target': sha(target), 'build_record': sha(record_path)}
        if before != after:
            raise ValueError('Base, target or build record changed during packaging')
        card = {
            'format': 'ootfa-user-test-packet-v1', 'build_id': build_id,
            'status': 'experimental-sample-for-user-testing', 'complete_translation': False,
            'source_revision': REVISION, 'base_version': 'Original USA NTSC1.0 big-endian z64',
            'base_sha256': BASE_SHA, 'base_md5': BASE_MD5, 'base_bytes': ROM_BYTES,
            'target_file': target.name, 'target_sha256': record['target_sha256'], 'target_bytes': profile['target_bytes'],
            'patch_file': patch.name, 'patch_sha256': sha(patch), 'patch_bytes': patch.stat().st_size,
            'messages_installed_and_readback': profile['messages'], 'pages_installed': profile['pages'],
            'remaining_original_messages': profile['remaining'], 'ui_labels_installed_and_readback': 34,
            'selected_id_sha256': record['selected_id_sha256'], 'readback': readbacks,
            'font': 'Vazirmatn I4 atlas; original stock Latin saved NAME',
            'atlas_glyphs': record['generated']['glyph_count'], 'atlas_bytes': record['generated']['atlas_bytes'],
            'native_choice_pages_verified': record.get('native_data_readback', {}).get('choice_pages', 0),
            'verified_padding_removed_bytes': record.get('padding_trim', {}).get('removed_bytes', 0),
            'crc6105_verified': True, 'independent_bps_roundtrip_verified': True,
            'base_and_target_unchanged': True, 'flips': tool,
            'build_record_sha256': before['build_record'], 'guide_sha256': hashlib.sha256(guide_data).hexdigest(),
            'observation': observation_data,
            'limitations': ['Apply only to the original USA1.0 base; never stack earlier patches',
                            f"{profile['remaining']} other messages, most UI and Persian name keyboard remain unfinished",
                            'Draft translation; not every installed message/UI state was played',
                            'Actual Android/Windows and full save/playthrough validation remain'],
            'rom_or_base_in_packet': False,
        }
        write_json(staged / 'manifest.json', card)
        (staged / 'USER_TEST_SAMPLE_FA.md').write_bytes(guide_data)
        (staged / 'BUILD_CARD_FA.md').write_text(
            '# کارت نمونهٔ آزمایشی فارسی زلدا\n\n'
            f'شناسه: `{build_id}`\n\n'
            f'هش ROM خروجی: `{record["target_sha256"]}`\n\n'
            f'پچ: `sample.bps`؛ SHA256: `{card["patch_sha256"]}`\n\n'
            f"{profile['messages']} پیام / {profile['pages']} صفحه و ۳۴ برچسب منو نصب و از ROM بازخوانی شدند. "
            f"{profile['remaining']} پیام دیگر و بیشتر رابط هنوز کامل نیستند. صفحه‌کلید نام هنوز لاتین است.\n\n"
            'پایه فقط USA NTSC1.0 اصلی با فرمت z64 است. پچ‌های قبلی را روی هم اعمال نکنید.\n\n'
            f'SHA256 پایه: `{BASE_SHA}`\n\n'
            'BPS با پیاده‌سازی مستقل اعمال و با ROM ساخت برابر شد؛ CRC6105 نیز صحیح است. '
            'این نتیجه به معنی آزمون تمام بازی، اندروید یا ویندوز نیست. دامنهٔ مشاهدهٔ واقعی فقط از manifest خوانده شود.\n',
            encoding='utf-8')
        (staged / 'REPORT_TEMPLATE_FA.txt').write_text(
            f'Build ID: {build_id}\nSHA256 ROM: {record["target_sha256"]}\n'
            'گوشی یا PC / نسخهٔ سیستم:\nشبیه‌ساز / نسخه / core / plugin:\n'
            'تنظیم حافظه و تغییرات:\nبوت و منو: passed / failed / not-run\n'
            'فارسی / نام / رنگ / پیشروی پیام:\nکنترل / صدا / خوانایی / کندی:\n'
            'Save داخل بازی / بستن کامل / Load دوباره:\n'
            'اشکال: انتظار، مشاهده، مراحل تکرار و نام صحنه:\n', encoding='utf-8')
        archive = portable_archive(staged)
        write_json(staged / 'packet-validation.json', {'format': 'ootfa-packet-validation-v1',
                   'build_id': build_id, 'independent_bps_apply': True, 'crc6105': True,
                   'source_target_record_unchanged': True, 'archive': archive})
        if output.exists() or output.is_symlink():
            raise FileExistsError('Packet destination appeared during creation')
        for path in staged.iterdir():
            if path.is_file():
                with path.open('rb') as stream:
                    os.fsync(stream.fileno())
        staged.rename(output)
    return {'build_id': build_id, 'packet': str(output.relative_to(ROOT)),
            'target_sha256': record['target_sha256'], 'patch_sha256': card['patch_sha256'], 'archive': archive}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', type=Path, default=ROOT / 'private/ootfa-v3-sample-20261030-build.json')
    parser.add_argument('--build-id', default='ootfa-v3-sample-20261030')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--base', type=Path, default=ROOT / 'private/base-us-10.z64')
    parser.add_argument('--flips', type=Path, default=ROOT / 'private/tools/flips-src/flips')
    parser.add_argument('--guide', type=Path, default=ROOT / 'docs/USER_TEST_SAMPLE_FA.md')
    parser.add_argument('--ui-readback', type=Path, default=ROOT / 'private/ootfa-v3-sample-20261030-ui-readback.json')
    parser.add_argument('--observation', type=Path, help='Optional explicit scoped observation of this exact ROM')
    args = parser.parse_args()
    output = args.output or ROOT / 'private/user-test-packets' / args.build_id
    print(json.dumps(package(args.record, args.build_id, output, base=args.base, flips=args.flips,
                             guide=args.guide, ui_readback=args.ui_readback, observation=args.observation),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
