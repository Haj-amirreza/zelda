#!/usr/bin/env python3
"""Prepare a version-bound external observer and optional scene-entry fixture.

This does not edit a ROM or save. The scripted input plugin reads exact live
GameState function pointers to locate PlayState. Optional scene transitions
change runtime data only and must be reported as injected test fixtures, never
as a controller-only journey or proof of all game logic.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex

ROOT = Path(__file__).resolve().parents[1]
ABI = 'zeldaret-oot-14759abf9abb4295de142cdc1452998630ea70fb-ntsc10-us'
SYMBOLS = {'play_main': 'Play_Main', 'play_destroy': 'Play_Destroy', 'save_context': 'gSaveContext'}


def symbol_addresses(linker: str) -> dict[str, int]:
    found = {}
    for key, name in SYMBOLS.items():
        values = re.findall(r'^\s*0x([0-9A-Fa-f]+)\s+' + re.escape(name) + r'\s*$', linker, re.M)
        if len(values) != 1:
            raise ValueError('Expected exactly one linker symbol: ' + name)
        address = int(values[0], 16)
        if not 0x80000400 <= address < 0x80400000 or address & 3:
            raise ValueError('Symbol is outside aligned4MB RAM: ' + name)
        found[key] = address
    return found


def configuration(linker: str, *, window: tuple[int, int] | None = None,
                  source_scene: int | None = None, entrance: int | None = None) -> str:
    addresses = symbol_addresses(linker)
    lines = ['# ' + ABI, '# External test observer; no ROM or save modification.']
    lines += [key + ' ' + format(value, '08x') for key, value in addresses.items()]
    if window is None:
        if source_scene is not None or entrance is not None:
            raise ValueError('A scene fixture needs a bounded frame window')
    else:
        if (len(window) != 2 or any(isinstance(i, bool) or not isinstance(i, int) for i in window) or
                not 0 < window[0] <= window[1] <= 1000000 or
                isinstance(source_scene, bool) or not isinstance(source_scene, int) or not 0 <= source_scene <= 0x6D or
                isinstance(entrance, bool) or not isinstance(entrance, int) or not 0 <= entrance <= 0x613):
            raise ValueError('Invalid bounded scene-entry fixture')
        lines += ['# Injected normal scene-transition fields; NOT controller-only play.',
                  f'scene {window[0]} {window[1]} {source_scene:x} {entrance:x}']
    return '\n'.join(lines) + '\n'


def prepare(linker_map: Path, rom: Path, output: Path, *, window: tuple[int, int] | None = None,
            source_scene: int | None = None, entrance: int | None = None) -> dict:
    if not output.resolve().is_relative_to((ROOT / 'private').resolve()):
        raise ValueError('Fixture outputs belong under ignored private/')
    if output.exists() or output.is_symlink():
        raise FileExistsError('Choose a fresh fixture directory')
    for path in (linker_map, rom):
        if path.is_symlink() or not path.is_file():
            raise ValueError('Expected regular immutable fixture input: ' + str(path))
    rom_data = rom.read_bytes()
    if rom_data[:4] != b'\x80\x37\x12\x40' or rom_data[0x3B:0x40] != b'CZLE\x00':
        raise ValueError('Fixture requires a normalized USA1.0-derived OoT ROM')
    linker_bytes = linker_map.read_bytes()
    text = configuration(linker_bytes.decode(), window=window, source_scene=source_scene, entrance=entrance)
    output.mkdir(parents=True)
    config = output / 'memory-config.txt'
    config.write_text(text)
    trace = output / 'memory-trace.jsonl'
    result = {'format': 'ootfa-external-emulator-fixture-v1', 'abi': ABI,
              'rom': str(rom.resolve()), 'rom_sha256': hashlib.sha256(rom_data).hexdigest(),
              'map': str(linker_map.resolve()), 'map_sha256': hashlib.sha256(linker_bytes).hexdigest(),
              'config': str(config.resolve()), 'config_sha256': hashlib.sha256(text.encode()).hexdigest(),
              'trace': str(trace.resolve()), 'scene_injection_requested': window is not None,
              'scene_frame_window': window, 'expected_source_scene': source_scene, 'target_entrance': entrance,
              'rom_or_save_changed': False,
              'limitation': 'Caller must use the exact ROM/map pair from its verified build; injected scene entry does not prove the normal journey.'}
    (output / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--map', type=Path, required=True, dest='linker_map')
    parser.add_argument('--rom', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scene-window', help='First:last render frame for a one-time bounded scene entry')
    parser.add_argument('--from-scene', type=lambda s: int(s, 0))
    parser.add_argument('--entrance', type=lambda s: int(s, 0))
    args = parser.parse_args()
    try:
        window = tuple(map(int, args.scene_window.split(':'))) if args.scene_window else None
        result = prepare(args.linker_map, args.rom, args.output, window=window,
                         source_scene=args.from_scene, entrance=args.entrance)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    print('Set for the subsequent emulator_check.py command only:')
    print('OOTFA_MEMORY_CONFIG=' + shlex.quote(result['config']) + ' OOTFA_MEMORY_TRACE=' + shlex.quote(result['trace']))


if __name__ == '__main__':
    main()
