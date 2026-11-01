#!/usr/bin/env python3
"""Run user-provided N64 ROMs with local Mupen64Plus/Xvfb and save evidence.

The harness is original project code. Runtime screenshots, logs and saves stay
in private/ because they may contain game assets.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import time

from PIL import Image, ImageStat


def seed_sram_copy(seed: Path, saves: Path, rom: Path) -> dict:
    """Copy an explicit32KiB fixture to this run's MD5-keyed Mupen save name.

    The source is never passed to the emulator and must remain byte-identical.
    Mupen64Plus2.6 names SRAM as header-title + first8uppercaseROM-MD5 + .sra;
    copying a previous version's filename unchanged would silently miss it.
    This seeds a fixture, not evidence that ordinary progress-saving works.
    """
    seed = seed.absolute()
    if seed.is_symlink() or not seed.is_file():
        raise ValueError('SRAM seed must be a regular file, not a symlink')
    raw = seed.read_bytes()
    if len(raw) != 32768:
        raise ValueError('Expected an exact32768-byte N64 SRAM fixture')
    rom_bytes = rom.read_bytes()
    if rom_bytes[:4] != b'\x80\x37\x12\x40':
        raise ValueError('SRAM filename derivation requires a normalized z64 ROM')
    title = rom_bytes[0x20:0x34].decode('ascii', errors='strict').rstrip(' \0')
    if not title or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _-().!' for c in title):
        raise ValueError('Unsupported ROM title for safe Mupen SRAM filename')
    filename = title + '-' + hashlib.md5(rom_bytes).hexdigest()[:8].upper() + '.sra'
    target = saves / filename
    before = hashlib.sha256(raw).hexdigest()
    with target.open('xb') as stream:
        stream.write(raw)
    copied = hashlib.sha256(target.read_bytes()).hexdigest()
    if copied != before or hashlib.sha256(seed.read_bytes()).hexdigest() != before:
        raise RuntimeError('SRAM fixture copy or source changed during preparation')
    return {'source': str(seed), 'source_bytes': len(raw), 'source_sha256': before,
            'copied_as': filename, 'initial_copy_sha256': copied,
            'source_preserved_at_copy': True,
            'scope': 'Copied test fixture; not a natural gameplay-save/reload test'}


def verify_seed_preserved(seed: dict | None) -> None:
    if seed is not None and hashlib.sha256(Path(seed['source']).read_bytes()).hexdigest() != seed['source_sha256']:
        raise RuntimeError('Original SRAM fixture changed during emulator execution')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("output", type=Path, help="New directory for this run")
    parser.add_argument("--frames", default="60,300,600")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--gfx", choices=["rice", "glide64mk2"], default="rice")
    parser.add_argument("--input-sdl", action="store_true")
    parser.add_argument("--input-script", type=Path, help="Deterministic poll events: first last buttons_hex x y")
    parser.add_argument("--input-clock", choices=["polls", "frames"], default="polls")
    parser.add_argument("--seed-sram", type=Path, help="Copy an existing32KiB SRAM fixture into this new run only")
    parser.add_argument("--set", action="append", default=[], dest="settings")
    args = parser.parse_args()
    frames = [int(value) for value in args.frames.split(",")]
    if not frames or frames != sorted(set(frames)) or frames[0] <= 0:
        parser.error("Frames must be unique, positive and increasing")
    rom = args.rom.resolve(strict=True)
    output = args.output.absolute()
    output.mkdir(parents=True, exist_ok=False)
    project = Path(__file__).resolve().parents[1]
    directory = project / "private/emulator"
    root = directory / "root"
    for name in ("screenshots", "config", "cache", "data", "saves", "runtime"):
        (output / name).mkdir()
    (output / "runtime").chmod(0o700)
    seed = seed_sram_copy(args.seed_sram, output / 'saves', rom) if args.seed_sram else None
    if seed is not None:
        (output / 'sram-seed.json').write_text(json.dumps(seed, indent=2) + '\n')
    env = os.environ.copy()
    env.update({
        "LIBGL_ALWAYS_SOFTWARE": "1", "SDL_AUDIODRIVER": "dummy",
        "XDG_CONFIG_HOME": str(output / "config"),
        "XDG_DATA_HOME": str(output / "data"),
        "XDG_CACHE_HOME": str(output / "cache"),
        "XDG_RUNTIME_DIR": str(output / "runtime"),
        "MESA_SHADER_CACHE_DIR": str(output / "cache"),
        "LD_LIBRARY_PATH": str(root / "usr/lib/x86_64-linux-gnu") +
            (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else ""),
    })
    input_plugin = "mupen64plus-input-sdl.so" if args.input_sdl else "dummy"
    if args.input_script:
        script = args.input_script.resolve(strict=True)
        # Keep the loaded shared object immutable for every emulator process.
        # Concurrent runs must not truncate another process's mapped plugin.
        plugin = output / "scripted-input.so"
        subprocess.run(["cc", "-std=c99", "-shared", "-fPIC", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(project / "native/scripted_input.c"), "-o", str(plugin)], check=True)
        copied = output / "input-events.txt"
        copied.write_bytes(script.read_bytes())
        env["OOTFA_INPUT_SCRIPT"] = str(copied)
        if args.input_clock == "frames":
            env["OOTFA_FRAME_SHOTS"] = args.frames
        input_plugin = str(plugin)
    read_fd, write_fd = os.pipe()
    started = time.monotonic()
    xvfb = None
    try:
        with (output / "xvfb.log").open("wb") as xlog:
            xvfb = subprocess.Popen([
                str(root / "usr/bin/Xvfb"), "-displayfd", str(write_fd),
                "-screen", "0", "640x480x24", "-nolisten", "tcp", "-ac",
            ], env=env, pass_fds=(write_fd,), stdout=xlog, stderr=xlog)
            os.close(write_fd)
            write_fd = None
            if not select.select([read_fd], [], [], 15)[0]:
                raise RuntimeError("Xvfb did not provide a display within 15 seconds")
            display = os.read(read_fd, 32).decode("ascii").strip()
            if not display.isdigit():
                raise RuntimeError("Xvfb startup failed; see xvfb.log")
            env["DISPLAY"] = ":" + display
            command = [
                str(root / "usr/games/mupen64plus"),
                "--corelib", str(root / "usr/lib/x86_64-linux-gnu/libmupen64plus.so.2"),
                "--configdir", str(output / "config"),
                "--datadir", str(root / "usr/share/games/mupen64plus"),
                "--plugindir", str(root / "usr/lib/x86_64-linux-gnu/mupen64plus"),
                "--sshotdir", str(output / "screenshots"),
                "--gfx", "mupen64plus-video-" + args.gfx + ".so",
                "--audio", "dummy", "--input", input_plugin,
                "--rsp", "mupen64plus-rsp-hle.so", "--resolution", "640x480",
                "--windowed", "--nospeedlimit", "--testshots", args.frames,
                "--set", "Core[SaveSRAMPath]=" + str(output / "saves"),
                "--set", "Core[SaveStatePath]=" + str(output / "saves"),
            ]
            for setting in args.settings:
                command.extend(["--set", setting])
            command.append(str(rom))
            with (output / "mupen64plus.log").open("wb") as log:
                result = subprocess.run(command, env=env, stdout=log, stderr=log, timeout=args.timeout)
            if result.returncode:
                raise RuntimeError(f"Mupen64Plus failed with exit {result.returncode}; see log")
    finally:
        os.close(read_fd)
        if write_fd is not None:
            os.close(write_fd)
        if xvfb is not None:
            xvfb.terminate()
            try:
                xvfb.wait(timeout=10)
            except subprocess.TimeoutExpired:
                xvfb.kill()
                xvfb.wait()
        verify_seed_preserved(seed)
    captures = sorted((output / "screenshots").glob("*.png"))
    if len(captures) != len(frames):
        raise RuntimeError(f"Expected {len(frames)} screenshots, found {len(captures)}")
    evidence = []
    for frame, path in zip(frames, captures):
        with Image.open(path) as image:
            image.load()
            if image.size != (640, 480):
                raise RuntimeError(f"Unexpected capture dimensions: {image.size}")
            extrema = image.convert("RGB").getextrema()
            if all(low == high for low, high in extrema):
                raise RuntimeError(f"Uniform frame {frame}: rendering readiness is unproven")
            evidence.append({
                "frame": frame, "file": str(path.relative_to(output)),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "extrema": extrema, "mean_rgb": ImageStat.Stat(image.convert("RGB")).mean,
            })
    summary = {
        "status": "nonuniform_frames_captured",
        "limitation": "Captures establish rendered output only; inspect them. They do not establish full game compatibility or translation.",
        "rom_sha256": hashlib.sha256(rom.read_bytes()).hexdigest(),
        "input_clock": args.input_clock if args.input_script else None,
        "frames": evidence, "elapsed_seconds": round(time.monotonic() - started, 2),
        "command": command,
    }
    if seed is not None:
        summary['sram_seed'] = {**seed, 'source_preserved_after_run': True}
    (output / "evidence.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
