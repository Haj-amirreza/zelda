#!/usr/bin/env python3
"""Fontless En_Mag adapter; preserves every accepted title-v1 texture byte."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct

ROOT = Path(__file__).resolve().parents[2]
V1_PATH = ROOT / 'native/title_fa_v1/build.py'
V1_SHA256 = 'c5f7fe99d378b53bbf5f2bda1a7261571ec08ae84f87559536886b56c34f8a7f'
PARENT_ASSETS = ROOT / 'private/title-v08-ready-r2'
PARENT_MANIFEST_SHA256 = '6ed1039545aa12ccc7b7369bf6d657661f5c2a89e003e161954a5a12e559df12'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if sha(V1_PATH) != V1_SHA256:
    raise ValueError('Frozen title-v1 adapter changed')
_spec = importlib.util.spec_from_file_location('ootfa_frozen_title_v1_for_v2', V1_PATH)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
ACTOR = base.ACTOR
HEADER = ACTOR.with_suffix('.h')
SOURCE_REVISION = base.SOURCE_REVISION
SOURCE_HASHES = dict(base.SOURCE_HASHES, **{
    str(HEADER): '139d7d6965f02dfab52e1c3f74881b4ac4cb5d774cb954c0b8d881354d5641cd',
    'include/font.h': '7e68ea1066fa899c80bfeed313f2574ac0af881b281e6ab8eb1c30185b0a8f8a',
    'include/actor.h': '4989b4376008620ce383ec651d5e6fadac85edc9d12d89e9d3066ea47bdec146',
    'include/actor_profile.h': 'affe363ef487656152d92c3676f7528ad36cf498115eaa454ac07e31433c2683',
    'src/code/z_kanfont.c': '3f9a42099d555795d229b5bf78db0fc77b62a9c13bfb0ac3427746bef8fea7b5',
    'src/n64dd/z_n64dd.c': 'f33ee8f9074bd609e8de50e3245401a8579ff3de65c1fc9664ca687ca3c25ba2',
})
FONT_SIZE = 0xE188
OLD_ACTOR_SIZE = 0xE318
NEW_ACTOR_SIZE = 0x190
LAYOUT = {
    'actor': 0x000, 'unk_14C': 0x13C, 'effectFadeInState': 0x140,
    'effectFadeInTimer': 0x142, 'globalState': 0x144, 'effectPrimLodFrac': 0x148,
    'effectPrimColor': 0x14C, 'effectEnvColor': 0x158, 'effectAlpha': 0x164,
    'mainAlpha': 0x168, 'subAlpha': 0x16C, 'copyrightAlpha': 0x170,
    'unk_E30C': 0x174, 'effectScroll': 0x176, 'unk_E310': 0x178,
    'copyrightAlphaStep': 0x17A, 'fadeOutAlphaStep': 0x17C,
    'unk_E316': 0x17E, 'unk_E318': 0x180, 'unk_E31C': 0x184,
    'unk_E320': 0x188, 'unk_E324': 0x18C,
}
MEMORY = {'sizeof_Font': FONT_SIZE, 'sizeof_Actor': 0x13C,
          'old_sizeof_EnMag': OLD_ACTOR_SIZE, 'new_sizeof_EnMag': NEW_ACTOR_SIZE,
          'bytes_reclaimed_per_title_actor': FONT_SIZE,
          'global_Font_MessageContext_PlayState_ABIs': 'unchanged',
          'layout_configuration': 'US NTSC 1.0 retail DEBUG_FEATURES=0; original header size comments describe debug layout'}


def audit_consumers(source: Path) -> dict:
    """Reject newly introduced external typed/fixed-offset title consumers."""
    allowed = {str(ACTOR), str(HEADER), 'src/n64dd/z_n64dd.c'}
    pattern = re.compile(r'\bEnMag\b|\bEnMag_\w+\b|\bEn_Mag_Profile\b|z_en_mag\.h|'
                         r'\bunk_E(?:30C|310|316|318|31C|320|324)\b|\b0x[Ee](?:328|2[Dd]8)\b')
    files = []
    for root in ('src', 'include', 'data'):
        for path in sorted((source / root).rglob('*')):
            if not path.is_file() or path.suffix not in {'.c', '.h', '.s', '.inc'}:
                continue
            matches = [(i, line) for i, line in enumerate(path.read_text(errors='replace').splitlines(), 1)
                       if pattern.search(line)]
            if not matches:
                continue
            relative = str(path.relative_to(source))
            if relative not in allowed:
                raise ValueError('External EnMag consumer requires a new audit: ' + relative)
            if relative == 'src/n64dd/z_n64dd.c' and matches != [(156, '// Used by EnMag and FileChoose')]:
                raise ValueError('n64dd title comment is no longer the only external mention')
            files.append({'path': relative, 'sha256': sha(path), 'matching_lines': [i for i, _ in matches]})
    return {'scanned_roots': ['src', 'include', 'data'], 'matching_files': files,
            'external_consumers': [], 'external_comment_only': 'src/n64dd/z_n64dd.c:156',
            'remaining_v1_font_uses': ['EnMag_Init local font pointer', 'EnMag_Init Font_LoadOrderedFont'],
            'loader_side_effect_audit': 'Font_LoadOrderedFont writes only the supplied Font buffers and invokes synchronous font/message DMA; no persistent global state is required by EnMag.'}


def checked_source(source: Path) -> dict:
    base.checked_source(source)
    for relative, expected in SOURCE_HASHES.items():
        path = source / relative
        if path.is_symlink() or sha(path) != expected:
            raise ValueError('Unsupported pinned fontless-title source: ' + relative)
    return audit_consumers(source)


def patch_source(original: str) -> str:
    """Only remove the now-unused constructor pointer and ordered-font DMA."""
    result = base.patch_source(original)
    pointer = '    Font* font = &this->font;\n'
    loader = '    Font_LoadOrderedFont(font);\n'
    if result.count(pointer) != 1 or result.count(loader) != 1:
        raise ValueError('Fontless title constructor anchors differ')
    result = result.replace(pointer, '').replace(loader, '')
    if re.search(r'this->font\b|\bFont_LoadOrderedFont\b|\bFont\s*\*', result):
        raise ValueError('A retail title font consumer remains')
    if result.count('    /**/ sizeof(EnMag),') != 1:
        raise ValueError('ActorProfile instance-size anchor differs')
    return result


def patch_header(original: str) -> str:
    if hashlib.sha256(original.encode()).hexdigest() != SOURCE_HASHES[str(HEADER)]:
        raise ValueError('EnMag header hash differs')
    member = '    /* 0x0150 */ Font font;\n'
    if original.count(member) != 1:
        raise ValueError('EnMag Font member anchor differs')
    result = original.replace(member, '')
    def offset(match):
        value = int(match[1], 16)
        if value >= 0xE2D8:
            value -= FONT_SIZE + 0x10
        elif value == 0x14C:
            value -= 0x10
        return '/* 0x%04X */' % value
    result = re.sub(r'/\* 0x([0-9A-F]{4}) \*/', offset, result)
    result = result.replace('} EnMag; // size = 0xE328', '} EnMag; // retail US size = 0x0190 (DEBUG_FEATURES=0)')
    if 'Font font;' in result or '0xE328' in result:
        raise ValueError('Fontless title header did not shrink')
    return result


def layout_probe() -> str:
    checks = [('font_size', 'sizeof(Font)', FONT_SIZE),
              ('actor_size', 'sizeof(Actor)', 0x13C),
              ('enmag_size', 'sizeof(EnMag)', NEW_ACTOR_SIZE),
              ('profile_size', 'sizeof(ActorProfile)', 0x20),
              ('profile_instance_offset', 'offsetof(ActorProfile, instanceSize)', 0x0C)]
    checks += [(key + '_offset', f'offsetof(EnMag, {key})', value) for key, value in LAYOUT.items()]
    source = '#include "z_en_mag.h"\n#include "stddef.h"\n\n'
    for name, expression, value in checks:
        source += f'typedef char OotfaTitleV2_{name}[({expression} == 0x{value:X}) ? 1 : -1];\n'
    source += '\nconst u32 gOotfaTitleV2LayoutProof[] = {\n'
    source += ''.join(f'    {expression},\n' for _name, expression, _value in checks)
    source += '};\n'
    return source


def generate(source: Path, output: Path) -> dict:
    audit = checked_source(source)
    parent = base.validate_assets(source, PARENT_ASSETS, PARENT_MANIFEST_SHA256)
    output = base.private_destination(output)
    if output == PARENT_ASSETS or output.exists():
        raise FileExistsError('Fontless title requires a fresh private directory')
    output.mkdir(parents=True)
    for entry in parent['entries']:
        for key in ('png', 'binary', 'inc'):
            shutil.copyfile(PARENT_ASSETS / entry[key], output / entry[key])
    for name in ('ootfa_title_fa_v1.inc', 'preview-layout.png', 'preview-no-controller-layout.png'):
        shutil.copyfile(PARENT_ASSETS / name, output / name)
    (output / 'z_en_mag.c').write_text(patch_source((source / ACTOR).read_text()))
    (output / 'z_en_mag.h').write_text(patch_header((source / HEADER).read_text()))
    (output / 'layout_probe.c').write_text(layout_probe())
    manifest = dict(parent)
    manifest.update({'format': 'ootfa-title-fa-v2', 'source_hashes': SOURCE_HASHES,
                     'source_patch_sha256': sha(output / 'z_en_mag.c'),
                     'header_patch_sha256': sha(output / 'z_en_mag.h'),
                     'layout_probe_sha256': sha(output / 'layout_probe.c'),
                     'parent_adapter_sha256': V1_SHA256,
                     'parent_manifest_sha256': PARENT_MANIFEST_SHA256,
                     'textures_identical_to_accepted_v1': True,
                     'memory': MEMORY, 'actor_field_offsets': LAYOUT, 'consumer_audit': audit,
                     'validation': {'converter': 'identical accepted-v1 PNG/binary/inc inputs',
                                    'compiler_layout': 'unrun', 'rom_readback': 'unrun',
                                    'emulator': 'unrun'}})
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return manifest


def validate_assets(source: Path, assets: Path, expected_sha: str) -> dict:
    audit = checked_source(source)
    parent = base.validate_assets(source, PARENT_ASSETS, PARENT_MANIFEST_SHA256)
    if sha(assets / 'manifest.json') != expected_sha:
        raise ValueError('Explicit title-v2 manifest hash differs')
    manifest = json.loads((assets / 'manifest.json').read_text())
    expected = {'format': 'ootfa-title-fa-v2', 'source_hashes': SOURCE_HASHES,
                'parent_adapter_sha256': V1_SHA256, 'parent_manifest_sha256': PARENT_MANIFEST_SHA256,
                'memory': MEMORY, 'actor_field_offsets': LAYOUT, 'consumer_audit': audit,
                'entries': parent['entries'], 'runtime_include_sha256': parent['runtime_include_sha256'],
                'texts': parent['texts'], 'textures_identical_to_accepted_v1': True}
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise ValueError('Title-v2 metadata differs: ' + key)
    for entry in manifest['entries']:
        for key in ('png', 'binary', 'inc'):
            path = assets / entry[key]
            if path.is_symlink() or not path.is_file() or path.parent != assets:
                raise ValueError('Expected regular title-v2 input')
            if sha(path) != sha(PARENT_ASSETS / entry[key]):
                raise ValueError('Title-v2 asset differs from accepted v1: ' + entry['symbol'])
    patches = {'z_en_mag.c': (patch_source((source / ACTOR).read_text()), 'source_patch_sha256'),
               'z_en_mag.h': (patch_header((source / HEADER).read_text()), 'header_patch_sha256'),
               'layout_probe.c': (layout_probe(), 'layout_probe_sha256')}
    for name, (expected_text, digest_key) in patches.items():
        path = assets / name
        if path.is_symlink() or path.read_text() != expected_text or sha(path) != manifest[digest_key]:
            raise ValueError('Title-v2 source/layout patch differs: ' + name)
    include = assets / 'ootfa_title_fa_v1.inc'
    if include.is_symlink() or sha(include) != parent['runtime_include_sha256']:
        raise ValueError('Title-v2 runtime textures differ from v1')
    return manifest


def install(source: Path, assets: Path, expected_sha: str, target: Path) -> dict:
    manifest = validate_assets(source, assets, expected_sha)
    if (not target.resolve().is_relative_to(ROOT / 'private/builds')
            or target.resolve() == source.resolve() or target.name.startswith('restored-')
            or re.search(r'oot-v[345](?:-|$)', target.name)
            or target.name == 'oot-v6-sample-20261102'):
        raise ValueError('Refusing title-v2 install into protected/historical tree')
    for relative in (ACTOR, HEADER):
        if sha(target / relative) != SOURCE_HASHES[str(relative)]:
            raise ValueError('Target title source/header is not pristine: ' + str(relative))
    for entry in manifest['entries']:
        if entry['target_png']:
            shutil.copyfile(assets / entry['png'], target / entry['target_png'])
    for name in ('z_en_mag.c', 'z_en_mag.h', 'ootfa_title_fa_v1.inc'):
        shutil.copyfile(assets / name, target / ACTOR.parent / name)
    return {'installed_source_sha256': sha(target / ACTOR),
            'installed_header_sha256': sha(target / HEADER),
            'asset_count': len(manifest['entries']), 'memory': MEMORY}


def verify(source: Path, assets: Path, expected_sha: str, target: Path) -> dict:
    manifest = validate_assets(source, assets, expected_sha)
    for relative, key in ((ACTOR, 'source_patch_sha256'), (HEADER, 'header_patch_sha256')):
        if sha(target / relative) != manifest[key]:
            raise ValueError('Installed title-v2 source/header differs')
    if sha(target / ACTOR.parent / 'ootfa_title_fa_v1.inc') != manifest['runtime_include_sha256']:
        raise ValueError('Installed title-v2 runtime include differs')
    records = []
    for entry in manifest['entries']:
        if not entry['target_png']:
            continue
        png = target / entry['target_png']
        inc = target / 'build/ntsc-1.0/assets/objects/object_mag' / entry['inc']
        if sha(png) != entry['png_sha256'] or base.inc_bytes(inc) != (assets / entry['binary']).read_bytes():
            raise ValueError('Installed title-v2 stock converter differs: ' + entry['symbol'])
        records.append({'symbol': entry['symbol'], 'binary_sha256': entry['binary_sha256'],
                        'byte_length': entry['byte_length'], 'segment_offset': entry['segment_offset']})
    return {'format': 'ootfa-title-fa-v2-verify', 'source_patch_sha256': sha(target / ACTOR),
            'header_patch_sha256': sha(target / HEADER), 'converter_assets': records,
            'runtime_texture_count': 3, 'memory': MEMORY,
            'rom_readback': 'unrun by this adapter', 'emulator': 'unrun by this adapter'}


def verify_object_payload(payload: bytes, original: bytes, assets: Path, expected_sha: str,
                          source: Path) -> dict:
    validate_assets(source, assets, expected_sha)
    # Every object texture is byte-identical to the frozen accepted parent.
    return base.verify_object_payload(payload, original, PARENT_ASSETS, PARENT_MANIFEST_SHA256, source)


def verify_overlay_payload(payload: bytes, assets: Path, expected_sha: str, source: Path) -> dict:
    validate_assets(source, assets, expected_sha)
    result = base.verify_overlay_payload(payload, PARENT_ASSETS, PARENT_MANIFEST_SHA256, source)
    result['memory'] = MEMORY
    return result


def verify_profile_payload(payload: bytes, offset: int) -> dict:
    """Use root's final-ELF-resolved En_Mag_Profile offset to read actual size."""
    if offset < 0 or offset % 4 or offset + 0x20 > len(payload):
        raise ValueError('Invalid En_Mag_Profile payload offset')
    actual = struct.unpack_from('>I', payload, offset + 0x0C)[0]
    if actual != NEW_ACTOR_SIZE:
        raise ValueError('Final En_Mag_Profile instanceSize did not shrink')
    return {'En_Mag_Profile_offset': hex(offset), 'instanceSize': actual,
            'old_instanceSize': OLD_ACTOR_SIZE, 'reclaimed_bytes': OLD_ACTOR_SIZE - actual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('generate', 'install', 'verify'))
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--assets', type=Path)
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--target', type=Path)
    args = parser.parse_args()
    if args.stage == 'generate':
        if args.output is None:
            parser.error('generate requires --output')
        result = generate(args.source, args.output)
        print(json.dumps({'manifest': str(args.output / 'manifest.json'),
                          'manifest_sha256': sha(args.output / 'manifest.json'),
                          'entries': len(result['entries']), 'memory': result['memory']}, indent=2))
    else:
        if args.assets is None or args.manifest_sha256 is None or args.target is None:
            parser.error('install/verify require --assets, --manifest-sha256 and --target')
        print(json.dumps((install if args.stage == 'install' else verify)(
            args.source, args.assets, args.manifest_sha256, args.target), indent=2))


if __name__ == '__main__':
    main()
