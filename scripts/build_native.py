#!/usr/bin/env python3
"""Compile an experimental MIPS/O32 object; this does not link an OoT ROM."""
import os
from pathlib import Path
import struct
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "build/native/ootfa_renderer.mips.o"


def main() -> int:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ)
    environment["ZIG_GLOBAL_CACHE_DIR"] = str(ROOT / "build/zig-global-cache")
    environment["ZIG_LOCAL_CACHE_DIR"] = str(ROOT / "build/zig-local-cache")
    subprocess.run([
        sys.executable, "-m", "ziglang", "cc", "-target", "mips-freestanding",
        "-mcpu=mips3-fp64+noabicalls", "-mabi=o32", "-fno-pic", "-ffreestanding",
        "-std=c99", "-Wall", "-Wextra", "-Werror", "-O2", "-g0", "-c",
        str(ROOT / "native/ootfa_renderer.c"), "-o", str(OUTPUT),
    ], check=True, cwd=ROOT, env=environment)
    data = OUTPUT.read_bytes()
    if data[:6] != b"\x7fELF\x01\x02" or struct.unpack_from(">H", data, 18)[0] != 8:
        raise ValueError("Compiler did not produce a 32-bit big-endian MIPS object")
    flags = struct.unpack_from(">I", data, 36)[0]
    if flags & 6 or not flags & 0x1000:
        raise ValueError("Expected non-PIC/non-CPIC O32 output")
    print(f"Built and checked ELF32 big-endian MIPS/O32: {OUTPUT}")
    print("Experimental object only; not linked into OoT or validated on N64.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
