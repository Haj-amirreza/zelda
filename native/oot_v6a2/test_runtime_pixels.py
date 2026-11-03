"""Run the exact v5 C adapter against private original-font pixel fixtures.

Only this runner is versioned.  Original ROM/font pixels and generated C headers
remain below ignored private/reviews, including when a test fails.  The C test's
pixel oracle examines the exported I4 cells rather than trusting advance widths.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from ootfa.font import compile_font
from ootfa.rom import FONT_DMA_INDEX, extract_dma_file, read_dma_table


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE_SHA256 = "c916ab315fbe82a22169bff13d6b866e9fddc907461eb6b0a227b82acdf5b506"
SOURCE_SHA256 = "3fa1499928a708a90981aeeffc923eaf339bb36fd022ebb4e5ea8a286fecc161"
STOCK_FONT_SHA256 = "2b84863bec464eafae7220c663d9f9897503e173f79ed1090ff89147670e88b5"
NAME_CHARACTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.- "
SOURCE_CANDIDATES = (
    ROOT / "private/builds/restored-20261030/zelda-oot-reference/src/code/z_message.c",
    ROOT / "private/v3-incomplete-before-ink-fix/oot-v3/src/code/z_message.c",
)


def pixel_bounds(cell: bytes) -> list[int]:
    """Independent row/column oracle, including low-nibble and empty cells."""
    if len(cell) != 128:
        raise ValueError("Expected a complete 16x16 I4 cell")
    left, top, right, bottom = 16, 16, 0, 0
    for y in range(16):
        for x in range(16):
            byte = cell[y * 8 + x // 2]
            intensity = byte & 15 if x % 2 else byte >> 4
            if intensity:
                left = min(left, x)
                top = min(top, y)
                right = max(right, x + 1)
                bottom = max(bottom, y + 1)
    return [left, top, right, bottom] if right else [0, 0, 0, 0]


def stock_widths(source: str) -> list[float]:
    block = re.search(r"f32 sFontWidths\[144\]\s*=\s*\{(.*?)\};", source, re.S)
    if not block:
        raise ValueError("Pinned source lacks its original width table")
    table = re.sub(r"/\*.*?\*/|//[^\n]*", "", block[1], flags=re.S)
    table = re.sub(r"#if OOT_NTSC\s*(.*?)#else\s*.*?#endif", r"\1", table, flags=re.S)
    if "#" in table:
        raise ValueError("Unrecognized width-table conditional")
    values = [float(value) for value in re.findall(r"([0-9]+\.[0-9]+)f", table)]
    if len(values) != 144:
        raise ValueError("Original width table does not have 144 entries")
    return values


def _bytes_declaration(name: str, data: bytes) -> str:
    rows = [", ".join(f"0x{byte:02x}" for byte in data[i:i + 16])
            for i in range(0, len(data), 16)]
    return f"static u8 {name}[{len(data)}] = {{\n    " + ",\n    ".join(rows) + "\n};\n"


def create_fixture(destination: Path) -> dict:
    """Generate a pinned private fixture; reject wrong present inputs."""
    rom_path = ROOT / "private/base-us-10.z64"
    source_path = next((p for p in SOURCE_CANDIDATES if p.is_file()), None)
    if not rom_path.is_file() or source_path is None:
        raise FileNotFoundError("Original private USA1.0 ROM/message source unavailable")
    rom = rom_path.read_bytes()
    source_bytes = source_path.read_bytes()
    if hashlib.sha256(rom).hexdigest() != BASE_SHA256:
        raise ValueError("Present base ROM differs from original USA1.0")
    if hashlib.sha256(source_bytes).hexdigest() != SOURCE_SHA256:
        raise ValueError("Present stock message source differs from pinned revision")
    stock = extract_dma_file(rom, read_dma_table(rom)[FONT_DMA_INDEX])
    if hashlib.sha256(stock).hexdigest() != STOCK_FONT_SHA256:
        raise ValueError("Present stock font differs from original USA1.0 DMA21")
    if len(stock) != 139 * 128:
        raise ValueError("Unexpected count of complete stock I4 cells")
    widths = stock_widths(source_bytes.decode("utf-8"))
    destination.mkdir(parents=True, exist_ok=True)
    font = compile_font(ROOT / "assets/fonts/Vazirmatn-Regular.ttf", destination / "font", ["jfT"])
    atlas = (destination / "font/glyphs.i4").read_bytes()
    by_char = {entry["character"]: entry for entry in font["glyphs"]}
    custom = b"".join(atlas[by_char[c]["offset"]:by_char[c]["offset"] + 128] for c in "jfT")
    custom_bounds = [pixel_bounds(custom[i * 128:(i + 1) * 128]) for i in range(3)]
    name_bounds = [pixel_bounds(stock[i * 128:(i + 1) * 128]) for i in range(95)]
    allowed = [int(chr(code) in NAME_CHARACTERS) for code in range(32, 127)]
    lines = ["/* Private actual-pixel fixture; never commit this generated file. */\n",
             "#define OOTFA_V6_GLYPH_COUNT 3\n#define OOTFA_V6_REAL_PIXELS 1\n"
             "#define OOTFA_V6_STOCK_CELL_COUNT 139\n",
             _bytes_declaration("sOotfaV6Atlas", custom),
             _bytes_declaration("sOotfaV6StockPixels", stock)]
    for name, rows in (("sOotfaV6GlyphInk", custom_bounds), ("sOotfaV6NameInk", name_bounds)):
        lines.append(f"static u8 {name}[{len(rows)}][4] = {{\n" +
                     ",\n".join("    {" + ", ".join(map(str, row)) + "}" for row in rows) + "\n};\n")
    lines.append("static u8 sOotfaV6NameAllowed[95] = {" + ", ".join(map(str, allowed)) + "};\n")
    lines.append("static float sFontWidths[144] = {" + ", ".join(f"{w:.1f}f" for w in widths) + "};\n")
    header = destination / "actual_pixels.h"
    header.write_text("".join(lines), encoding="utf-8")
    manifest = {
        "format": "ootfa-v6-runtime-pixel-fixture-v1",
        "rom_sha256": BASE_SHA256,
        "source_path": str(source_path.relative_to(ROOT)),
        "source_sha256": SOURCE_SHA256,
        "stock_font_dma_index": FONT_DMA_INDEX,
        "stock_font_sha256": STOCK_FONT_SHA256,
        "vazirmatn_sha256": font["font_sha256"],
        "custom_characters": "jfT",
        "custom_bounds": custom_bounds,
        "custom_texture_shift_x": {c: by_char[c]["texture_shift_x"] for c in "jfT"},
        "custom_advance": {c: by_char[c]["advance"] for c in "jfT"},
        "header": str(header),
        "header_sha256": hashlib.sha256(header.read_bytes()).hexdigest(),
        "oracle": "independent 16x16 row/column scan of actual quantized I4 pixels",
        "commands": [],
    }
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


class RuntimePixelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (ROOT / "private/base-us-10.z64").is_file() or not any(p.is_file() for p in SOURCE_CANDIDATES):
            raise unittest.SkipTest("Original private USA1.0 ROM/message source unavailable")
        reviews = ROOT / "private/reviews"
        reviews.mkdir(parents=True, exist_ok=True)
        cls.evidence = Path(tempfile.mkdtemp(prefix="v6-runtime-pixels-", dir=reviews))
        cls.manifest = create_fixture(cls.evidence)
        cls.compiler = shutil.which("cc")
        if cls.compiler is None:
            raise RuntimeError("A C99 compiler is required for the runtime checks")

    def _run(self, sanitized: bool):
        label = "asan-ubsan" if sanitized else "strict-c99"
        binary = self.evidence / label
        command = [self.compiler, "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
                   f'-DOOTFA_V6_PIXEL_FIXTURE="{self.manifest["header"]}"']
        if sanitized:
            command += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g"]
        command += [str(HERE / "test_runtime.c"), "-o", str(binary)]
        self._command(label + "-compile", command)
        self._command(label + "-run", [str(binary)])

    def _command(self, label: str, command: list[str]):
        completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                   timeout=60, env=os.environ.copy(), check=False)
        (self.evidence / f"{label}.stdout").write_text(completed.stdout, encoding="utf-8")
        (self.evidence / f"{label}.stderr").write_text(completed.stderr, encoding="utf-8")
        self.manifest["commands"].append({"name": label, "argv": command, "exit_code": completed.returncode})
        (self.evidence / "manifest.json").write_text(json.dumps(self.manifest, indent=2) + "\n", encoding="utf-8")
        self.assertEqual(completed.returncode, 0,
                         f"{label} failed; evidence: {self.evidence}\n{completed.stdout}\n{completed.stderr}")
        if label.endswith("-run"):
            self.assertIn("native v6 exact runtime REAL ROM/Vazirmatn pixel matrix passed", completed.stdout)

    def test_actual_pixels_strict_c99(self):
        self._run(False)

    def test_actual_pixels_asan_ubsan(self):
        self._run(True)


if __name__ == "__main__":
    unittest.main()
