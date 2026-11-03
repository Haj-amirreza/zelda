#!/usr/bin/env python3
"""Build an isolated matching PAL1.1 reference from the existing private ROM.

Original helper only; no game source/assets/ROMs are distributed. The existing
pristine checkout, US builds and uploaded originals are read-only inputs.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REVISION = "14759abf9abb4295de142cdc1452998630ea70fb"
SOURCE = ROOT / "private/builds/restored-20261030/zelda-oot-reference"
TARGET = ROOT / "private/builds/oot-pal11-reference-20261102"
ROM = ROOT / "private/base-pal-11.z64"
ROM_SHA256 = "74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c"
EVIDENCE = ROOT / "private/reviews/pal11-baseline-20261102"
OPTIONS = ["VERSION=pal-1.1", "REGION=EU", "COMPARE=1", "NON_MATCHING=0",
           "COMPILER=ido", "ORIG_COMPILER=0", "N_THREADS=2"]
ARCHIVES = ("ido-5.3-recomp-linux.tar.gz", "ido-7.1-recomp-linux.tar.gz",
            "mips-binutils-egcs-2.9.5-linux.tar.gz", "mips-gcc-egcs-2.91.66-linux.tar.gz")


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def checked_output(command, cwd=ROOT):
    return subprocess.check_output(command, cwd=cwd, text=True).strip()


def environment():
    env = os.environ.copy()
    tools = ROOT / "private/toolchain"
    env["PATH"] = f"{tools}/bin:{tools}/root/usr/bin:" + env["PATH"]
    library = str(tools / "root/usr/lib/x86_64-linux-gnu")
    for name in ("LD_LIBRARY_PATH", "LIBRARY_PATH"):
        env[name] = library + (":" + env[name] if env.get(name) else "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def write(record):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "record.json").write_text(json.dumps(record, indent=2) + "\n")


def run(record, name, command, cwd=TARGET):
    item = {"name": name, "argv": list(map(str, command)), "cwd": str(cwd), "started_utc": now(),
            "status": "running", "stdout": str(EVIDENCE / f"{name}.stdout.log"),
            "stderr": str(EVIDENCE / f"{name}.stderr.log")}
    record["commands"].append(item)
    record["status"] = name + "-running"
    write(record)
    with Path(item["stdout"]).open("wb") as stdout, Path(item["stderr"]).open("wb") as stderr:
        completed = subprocess.run(command, cwd=cwd, env=environment(), stdout=stdout, stderr=stderr, check=False)
    item.update(status="passed" if completed.returncode == 0 else "failed",
                exit_code=completed.returncode, finished_utc=now())
    item.update(stdout_sha256=sha(Path(item["stdout"])), stderr_sha256=sha(Path(item["stderr"])))
    record["status"] = name + "-" + item["status"]
    write(record)
    if completed.returncode:
        raise RuntimeError(f"{name} failed ({completed.returncode}); see {item['stderr']}")


def protect(record):
    if checked_output(["git", "rev-parse", "HEAD"], SOURCE) != REVISION:
        raise ValueError("Pristine source revision differs from pin")
    if checked_output(["git", "status", "--porcelain", "--untracked-files=no"], SOURCE):
        raise ValueError("Pristine source has tracked edits")
    if sha(ROM) != ROM_SHA256:
        raise ValueError("Existing private PAL1.1 original differs from pin")
    for name, expected in record.get("protected_inputs", {}).items():
        if sha(ROOT / name) != expected:
            raise ValueError("Protected read-only input changed: " + name)


def prepare():
    if TARGET.exists() or TARGET.is_symlink() or (EVIDENCE / "record.json").exists():
        raise FileExistsError("Choose an unused isolated PAL reference/evidence destination")
    record = {"format": "ootfa-pal11-pristine-baseline-v1", "started_utc": now(), "commands": [],
              "source_revision": REVISION, "source": str(SOURCE), "target": str(TARGET),
              "input_rom": str(ROM), "input_rom_sha256": ROM_SHA256, "options": OPTIONS,
              "regional_policy": "Preserve original PAL50Hz/EU revision1; no USA conversion or Persian port",
              "protected_inputs": {}, "symlinks": []}
    protect(record)
    original = ROM.read_bytes()
    if original[:4] != b"\x80\x37\x12\x40" or original[0x3B:0x40] != b"NZLP\x01":
        raise ValueError("Expected normalized original PAL1.1 header NZLP revision1")
    record["input_header"] = {"title": original[0x20:0x34].decode().rstrip(),
                              "game_id_region_revision": original[0x3B:0x40].hex(),
                              "md5": hashlib.md5(original).hexdigest()}
    for path in (ROM, ROOT / "private/base-us-10.z64", SOURCE / "Makefile",
                 SOURCE / "src/code/z_message.c", SOURCE / "build/ntsc-1.0/oot-ntsc-1.0.z64",
                 SOURCE / "build/ntsc-1.0/oot-ntsc-1.0-compressed.z64"):
        record["protected_inputs"][str(path.relative_to(ROOT))] = sha(path)
    write(record)
    run(record, "clone-no-hardlinks", ["git", "clone", "--no-hardlinks", "--no-checkout", str(SOURCE), str(TARGET)], ROOT)
    run(record, "checkout-pin", ["git", "checkout", "--detach", REVISION])
    shutil.copyfile(ROM, TARGET / "baseroms/pal-1.1/baserom.z64")
    venv = SOURCE / ".venv"
    if not (venv / "bin/python3").is_file():
        raise FileNotFoundError("Existing pristine-build virtualenv unavailable")
    (TARGET / ".venv").symlink_to(venv, target_is_directory=True)
    record["symlinks"].append({"path": str(TARGET / ".venv"), "target": str(venv),
        "policy": "Interpreter/packages only; make venv recipe is explicitly skipped, no pip writes; PYTHONDONTWRITEBYTECODE=1"})
    archive_dir = TARGET / "tools/compiler_archives/archives"
    archive_dir.mkdir(parents=True)
    record["compiler_archives"] = []
    for name in ARCHIVES:
        source = SOURCE / "tools/compiler_archives/archives" / name
        signature = TARGET / "tools/compiler_archives/signatures" / (name + ".sha256")
        expected = signature.read_text().split()[0]
        if sha(source) != expected:
            raise ValueError("Existing compiler archive checksum differs: " + name)
        shutil.copy2(source, archive_dir / name)
        record["compiler_archives"].append({"name": name, "sha256": expected, "policy": "Copied existing verified archive; extraction/build stays inside new checkout"})
    record["status"] = "prepared-not-extracted"
    record["next_command"] = ".venv/bin/python native/pal_baseline_v1/build.py --stage setup"
    protect(record)
    write(record)
    return record


def stage(name):
    record = json.loads((EVIDENCE / "record.json").read_text())
    protect(record)
    if checked_output(["git", "rev-parse", "HEAD"], TARGET) != REVISION:
        raise ValueError("Independent PAL checkout revision differs")
    if checked_output(["git", "status", "--porcelain", "--untracked-files=no"], TARGET):
        raise ValueError("Independent PAL checkout has tracked source edits")
    if name == "setup":
        # The phony venv recipe upgrades pip/packages. Reuse the existing
        # verified environment without executing that mutating recipe.
        run(record, "setup-extract", ["make", "-j2", "-o", "venv", *OPTIONS, "setup"])
        record["next_command"] = ".venv/bin/python native/pal_baseline_v1/build.py --stage rom"
    elif name in {"rom", "compress"}:
        run(record, name, ["make", "-j2", *OPTIONS, name])
        record["next_command"] = ".venv/bin/python native/pal_baseline_v1/build.py --stage " + ("compress" if name == "rom" else "verify")
    elif name == "verify":
        built = TARGET / "build/pal-1.1/oot-pal-1.1-compressed.z64"
        uncompressed = TARGET / "build/pal-1.1/oot-pal-1.1.z64"
        if built.read_bytes() != ROM.read_bytes():
            raise ValueError("Compressed PAL baseline is not byte-identical to the private original")
        record["outputs"] = [{"path": str(p), "bytes": p.stat().st_size, "sha256": sha(p),
                              "md5": hashlib.md5(p.read_bytes()).hexdigest()}
                             for p in (uncompressed, built)]
        record["compressed_byte_identical_to_original"] = True
        record["status"] = "pristine-pal11-matched-no-persian-port"
        record["completed_utc"] = now()
        record["next_command"] = "PAL baseline established; regional Persian adapter design remains unimplemented"
    protect(record)
    write(record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("prepare", "setup", "rom", "compress", "verify"))
    args = parser.parse_args()
    try:
        result = prepare() if args.stage == "prepare" else stage(args.stage)
    except Exception as error:
        if (EVIDENCE / "record.json").exists():
            result = json.loads((EVIDENCE / "record.json").read_text())
            result["blocker"] = str(error)
            result["failed_stage"] = args.stage
            write(result)
        raise
    print(json.dumps({"status": result["status"], "record": str(EVIDENCE / "record.json"),
                      "next_command": result.get("next_command")}, indent=2))


if __name__ == "__main__":
    main()
