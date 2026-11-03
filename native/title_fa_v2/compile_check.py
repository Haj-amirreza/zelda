#!/usr/bin/env python3
"""Compile real EnMag/profile/layout proofs with canonical GCC and IDO flags."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import struct
import subprocess

spec = importlib.util.spec_from_file_location('fontless_title_adapter', Path(__file__).with_name('build.py'))
title = importlib.util.module_from_spec(spec)
spec.loader.exec_module(title)

DEFINES = ['-DPLATFORM_N64=1', '-DPLATFORM_GC=0', '-DPLATFORM_IQUE=0',
           '-DOOT_VERSION=NTSC_1_0', '-DOOT_REVISION=0', '-DOOT_REGION=REGION_US',
           '-DLIBULTRA_VERSION=LIBULTRA_VERSION_I', '-DLIBULTRA_PATCH=1',
           '-DDEBUG_FEATURES=0', '-DNDEBUG', '-DF3DEX_GBI_2']
INCLUDES = ['-Iinclude', '-Iinclude/libc', '-Ibuild/ntsc-1.0', '-I.', '-Iextracted/ntsc-1.0']
GCC = ['gcc', '-nostdinc', '-fno-builtin', '-funsigned-char', '-std=gnu90', '-D_LANGUAGE_C',
       '-D_MIPS_ISA_MIPS2=2', '-D_MIPS_ISA=_MIPS_ISA_MIPS2', '-D_ABIO32=1',
       '-D_MIPS_SIM=_ABIO32', '-D_MIPS_SZINT=32', '-D_MIPS_SZLONG=32', '-D_MIPS_SZPTR=32',
       *DEFINES, *INCLUDES, '-Wall', '-Wextra', '-Wno-format-security', '-Wno-unknown-pragmas',
       '-Wno-missing-braces', '-Werror=implicit-int', '-Werror=implicit-function-declaration',
       '-Werror=int-conversion', '-Werror=incompatible-pointer-types', '-Wno-unused-parameter', '-m32']
IDO = ['./tools/preprocess.sh', '-v', 'ntsc-1.0', '-i', 'iconv', '--',
       'tools/ido_recomp/linux/7.1/cc', '-c', *DEFINES, '-G', '0', '-non_shared',
       '-fullwarn', '-verbose', '-Xcpluscomm', *INCLUDES, '-Wab,-r4300_mul',
       '-woff', '516,609,649,838,712,807', '-mips2', '-O2', '-g3']


def elf32_symbol(path: Path, name: str) -> tuple[bytes, dict]:
    """Read an initialized symbol from a relocatable ELF32 object."""
    data = path.read_bytes()
    if data[:5] != b'\x7fELF\x01' or data[5] not in (1, 2):
        raise ValueError('Expected ELF32 object')
    endian = '<' if data[5] == 1 else '>'
    header = struct.unpack_from(endian + 'HHIIIIIHHHHHH', data, 16)
    if header[0] != 1:
        raise ValueError('Expected relocatable compiler object')
    sections = [struct.unpack_from(endian + '10I', data, header[5] + i * header[10])
                for i in range(header[11])]
    for symtab in sections:
        if symtab[1] != 2:
            continue
        strings_section = sections[symtab[6]]
        strings = data[strings_section[4]:strings_section[4] + strings_section[5]]
        for offset in range(symtab[4], symtab[4] + symtab[5], symtab[9]):
            symbol = struct.unpack_from(endian + 'IIIBBH', data, offset)
            start = symbol[0]
            end = strings.find(b'\x00', start)
            if strings[start:end].decode() != name:
                continue
            section = sections[symbol[5]]
            start = section[4] + symbol[1]
            return data[start:start + symbol[2]], {'value': symbol[1], 'size': symbol[2],
                    'section_index': symbol[5], 'endian': endian, 'elf_machine': header[1]}
    raise ValueError('Missing compiler proof symbol: ' + name)


def run(source: Path, assets: Path, expected_sha: str) -> dict:
    manifest = title.validate_assets(source, assets, expected_sha)
    output = assets / 'compiler-check'
    output.mkdir(exist_ok=True)
    commands = []
    def command(arguments):
        args = [str(x) for x in arguments]
        # Positional arguments keep paths and compiler flags out of shell code.
        shell = 'source /workspace/zelda/private/toolchain/activate.sh\nexec "$@"'
        result = subprocess.run(['bash', '-c', shell, 'title-fontless-compile', *args],
                                cwd=source, capture_output=True, text=True)
        record = {'argv': args, 'returncode': result.returncode,
                  'stdout': result.stdout, 'stderr': result.stderr}
        commands.append(record)
        if result.returncode:
            (output / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
            raise RuntimeError('Title compiler check failed: ' + result.stderr)
    title_include = '-I' + str(source / title.ACTOR.parent)
    command([*GCC, '-fsyntax-only', assets / 'z_en_mag.c'])
    actor_object = output / 'title-v2-ido.o'
    command([*IDO, '-o', actor_object, assets / 'z_en_mag.c'])
    old_actor_object = output / 'title-v1-ido.o'
    command([*IDO, title_include, '-o', old_actor_object, title.PARENT_ASSETS / 'z_en_mag.c'])
    proof = assets / 'layout_probe.c'
    expected = [title.FONT_SIZE, 0x13C, title.NEW_ACTOR_SIZE, 0x20, 0x0C, *title.LAYOUT.values()]
    probes = []
    for compiler, args in (('gcc', GCC), ('ido', IDO)):
        destination = output / ('layout-' + compiler + '.o')
        flags = ['-c'] if compiler == 'gcc' else []
        command([*args, *flags, '-o', destination, proof])
        raw, metadata = elf32_symbol(destination, 'gOotfaTitleV2LayoutProof')
        values = list(struct.unpack(metadata['endian'] + str(len(raw)//4) + 'I', raw))
        if values != expected:
            raise ValueError('Compiler EnMag layout proof differs: ' + compiler)
        probes.append({'compiler': compiler, 'object_sha256': title.sha(destination),
                       'values': values, 'elf_machine': metadata['elf_machine']})
    new_profile, new_meta = elf32_symbol(actor_object, 'En_Mag_Profile')
    old_profile, old_meta = elf32_symbol(old_actor_object, 'En_Mag_Profile')
    if (new_meta['endian'] != '>' or old_meta['endian'] != '>'
            or new_profile[:12] != old_profile[:12]
            or struct.unpack_from('>I', old_profile, 12)[0] != title.OLD_ACTOR_SIZE):
        raise ValueError('ActorProfile header/baseline differs')
    profile_check = title.verify_profile_payload(new_profile, 0)
    result = {'format': 'ootfa-title-fa-v2-compiler-check', 'manifest_sha256': expected_sha,
              'source_patch_sha256': manifest['source_patch_sha256'],
              'header_patch_sha256': manifest['header_patch_sha256'],
              'gcc_syntax': 'passed', 'ido_mips2_O2': 'passed',
              'actor_profile': profile_check, 'profile_prefix_unchanged': new_profile[:12].hex(),
              'layout_proofs': probes, 'memory': title.MEMORY,
              'global_ABIs': 'original headers and sizeof(Font)/sizeof(Actor) retained',
              'textures': 'all 15 accepted-v1 PNG/binary/inc and runtime include byte-identical',
              'emulator_heap_boot': 'unrun',
              'objects': {path.name: title.sha(path) for path in (actor_object, old_actor_object)}}
    (output / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
    (output / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.source.resolve(), args.assets.resolve(), args.manifest_sha256), indent=2))
