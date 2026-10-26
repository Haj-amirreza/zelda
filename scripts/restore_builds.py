#!/usr/bin/env python3
"""Verify the saved local build-tree archive, optionally restore missing trees.

The archive contains private extracted assets. It is not part of Git. Restore
only a self-created archive whose SHA256 matches the saved project checkpoint.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "private/checkpoints/oot-build-trees.tar.gz"
TREES = ("zelda-oot-reference", "zelda-oot-persian")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Restore only if both destination trees are absent")
    parser.add_argument("--destination", type=Path, default=Path("/tmp"))
    args = parser.parse_args()
    state = json.loads((ROOT / "PROJECT_STATE.json").read_text())
    expected = next(record for record in state["artifacts"] if record["path"] == ARCHIVE)
    archive = ROOT / ARCHIVE
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected.get("sha256") or archive.stat().st_size != expected.get("bytes"):
        raise ValueError("Archive differs from saved checkpoint; do not restore it")
    print(f"Archive SHA256 and size verified: {archive}")
    if not args.restore:
        print("Verification only; no files changed.")
        return
    destination = args.destination.resolve(strict=True)
    existing = [destination / name for name in TREES if (destination / name).exists() or (destination / name).is_symlink()]
    if existing:
        raise FileExistsError("Refusing to overwrite existing build trees: " + ", ".join(map(str, existing)))
    subprocess.run(["tar", "-xzf", str(archive), "-C", str(destination)], check=True)
    if not all((destination / tree / "src/code/z_message.c").is_file() for tree in TREES):
        raise RuntimeError("Restore did not produce the expected source trees")
    print("Restored both build trees. Activate private/toolchain/activate.sh before building.")


if __name__ == "__main__":
    main()
