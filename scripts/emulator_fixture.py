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
import math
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


def checked_position(placement: dict):
    if not isinstance(placement, dict):
        raise ValueError('Expected a bounded player-placement object')
    period, scene, xyz, yaw = (placement.get(key) for key in ('window', 'scene', 'xyz', 'yaw'))
    if (not isinstance(period, (tuple, list)) or len(period) != 2 or
            any(isinstance(i, bool) or not isinstance(i, int) for i in period) or
            not 0 < period[0] <= period[1] <= 1000000 or
            isinstance(scene, bool) or not isinstance(scene, int) or not 0 <= scene <= 0x6D or
            isinstance(yaw, bool) or not isinstance(yaw, int) or not 0 <= yaw <= 65535 or
            not isinstance(xyz, (tuple, list)) or len(xyz) != 3 or
            any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not -32768 <= x <= 32768 for x in xyz)):
        raise ValueError('Invalid bounded player-placement fixture')
    return period, scene, xyz, yaw


def configuration(linker: str, *, window: tuple[int, int] | None = None,
                  source_scene: int | None = None, entrance: int | None = None,
                  placement: dict | None = None, second_placement: dict | None = None) -> str:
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
    if placement is not None:
        period, scene, xyz, yaw = checked_position(placement)
        lines += ['# Explicit injected player placement; no NPC/dialogue/inventory edits.',
                  f"position {period[0]} {period[1]} {scene:x} " + ' '.join(format(x, '.7g') for x in xyz) + f' {yaw:x}']
    if second_placement is not None:
        period, scene, xyz, yaw = checked_position(second_placement)
        room = second_placement.get('room')
        if (placement is None or period[0] <= placement['window'][1] or
                isinstance(room, bool) or not isinstance(room, int) or not 0 <= room <= 63):
            raise ValueError('Second placement requires a later window and a loaded-room guard')
        lines += ['# Second one-time placement only after first and requested room fully loads.',
                  f"position2 {period[0]} {period[1]} {scene:x} {room:x} " +
                  ' '.join(format(x, '.7g') for x in xyz) + f' {yaw:x}']
    return '\n'.join(lines) + '\n'


def prepare(linker_map: Path, rom: Path, output: Path, *, window: tuple[int, int] | None = None,
            source_scene: int | None = None, entrance: int | None = None,
            placement: dict | None = None, second_placement: dict | None = None) -> dict:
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
    text = configuration(linker_bytes.decode(), window=window, source_scene=source_scene, entrance=entrance,
                         placement=placement, second_placement=second_placement)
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
              'player_placement': placement, 'position_injection_requested': placement is not None,
              'second_player_placement': second_placement,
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
    parser.add_argument('--place-window', help='Optional first:last frame for one guarded player placement')
    parser.add_argument('--place-scene', type=lambda s: int(s, 0))
    parser.add_argument('--place-xyz', help='Optional x,y,z, bounded finite world coordinates')
    parser.add_argument('--place-yaw', type=lambda s: int(s, 0), default=0)
    parser.add_argument('--place2-window', help='Later first:last frame, guarded by fully loaded room')
    parser.add_argument('--place2-scene', type=lambda s: int(s, 0))
    parser.add_argument('--place2-room', type=lambda s: int(s, 0))
    parser.add_argument('--place2-xyz')
    parser.add_argument('--place2-yaw', type=lambda s: int(s, 0), default=0)
    args = parser.parse_args()
    try:
        window = tuple(map(int, args.scene_window.split(':'))) if args.scene_window else None
        placement = None
        if args.place_window or args.place_xyz or args.place_scene is not None:
            if not args.place_window or not args.place_xyz or args.place_scene is None:
                raise ValueError('Player placement requires window, scene and xyz together')
            placement = {'window': tuple(map(int, args.place_window.split(':'))),
                         'scene': args.place_scene, 'xyz': tuple(map(float, args.place_xyz.split(','))),
                         'yaw': args.place_yaw}
        second = None
        if args.place2_window or args.place2_xyz or args.place2_scene is not None or args.place2_room is not None:
            if not args.place2_window or not args.place2_xyz or args.place2_scene is None or args.place2_room is None:
                raise ValueError('Second placement requires window, scene, room and xyz together')
            second = {'window': tuple(map(int, args.place2_window.split(':'))),
                      'scene': args.place2_scene, 'room': args.place2_room,
                      'xyz': tuple(map(float, args.place2_xyz.split(','))), 'yaw': args.place2_yaw}
        result = prepare(args.linker_map, args.rom, args.output, window=window,
                         source_scene=args.from_scene, entrance=args.entrance,
                         placement=placement, second_placement=second)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    print('Set for the subsequent emulator_check.py command only:')
    print('OOTFA_MEMORY_CONFIG=' + shlex.quote(result['config']) + ' OOTFA_MEMORY_TRACE=' + shlex.quote(result['trace']))


if __name__ == '__main__':
    main()
