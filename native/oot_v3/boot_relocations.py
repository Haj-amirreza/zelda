"""Prove unchanged linked segments differ only by exact MIPS relocations.

Boot, overlays and scenes refer to moved code/BSS/VROM symbols. They cannot be
compared byte-for-byte with the original after inserting native code. This
checker retains that comparison for all non-relocation bits and independently
checks the new operands against the old operands and the emitted ELF symbols.
All ELF, intermediate objects and ROM data remain private.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import struct
import subprocess

REVISION = '14759abf9abb4295de142cdc1452998630ea70fb'
BUILD = Path('build/ntsc-1.0')
ELF_NAME = BUILD / 'oot-ntsc-1.0.elf'
TYPES = {2: 'R_MIPS_32', 4: 'R_MIPS_26', 5: 'R_MIPS_HI16', 6: 'R_MIPS_LO16'}
MASKS = {2: 0xFFFFFFFF, 4: 0x03FFFFFF, 5: 0xFFFF, 6: 0xFFFF}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Relocation:
    offset: int
    kind: int
    symbol: str
    symbol_value: int
    identity: tuple = ()


class Elf32BE:
    """Bounded reader for the pinned MIPS executable's sections and REL table."""
    def __init__(self, path: Path):
        if path.is_symlink():
            raise ValueError('ELF must be a regular file, not a symlink')
        self.path = path
        self.file = path.open('rb')
        self.size = path.stat().st_size
        try:
            self._read_headers()
        except Exception:
            self.file.close()
            raise

    def _read_headers(self):
        header = struct.unpack('>16sHHIIIIIHHHHHH', self.read(0, 52))
        if header[0][:7] != b'\x7fELF\x01\x02\x01' or header[1:4] != (2, 8, 1):
            raise ValueError('Expected a big-endian ELF32 MIPS executable')
        if header[11] != 40 or not 1 <= header[12] <= 65535 or header[13] >= header[12]:
            raise ValueError('Unexpected ELF section header geometry')
        raw = self.read(header[6], header[11] * header[12])
        self.sections = [struct.unpack_from('>IIIIIIIIII', raw, i * 40) for i in range(header[12])]
        strings = self.section_data(self.sections[header[13]])
        self.names = [self.string(strings, section[0]) for section in self.sections]
        if len(set(self.names)) != len(self.names):
            raise ValueError('Duplicate ELF section names')
        self.by_name = dict(zip(self.names, self.sections))
        self._symbols = {}
        self._strings = {}

    def read(self, offset: int, length: int) -> bytes:
        if offset < 0 or length < 0 or offset + length > self.size:
            raise ValueError('ELF read exceeds file bounds')
        self.file.seek(offset)
        data = self.file.read(length)
        if len(data) != length:
            raise ValueError('ELF file changed during verification')
        return data

    @staticmethod
    def string(table: bytes, offset: int) -> str:
        if not 0 <= offset < len(table):
            raise ValueError('Invalid ELF string-table offset')
        end = table.find(b'\0', offset)
        if end < 0:
            raise ValueError('Unterminated ELF string')
        return table[offset:end].decode('ascii')

    def section_data(self, section: tuple) -> bytes:
        if section[1] == 8:
            raise ValueError('Cannot read NOBITS as ROM bytes')
        return self.read(section[4], section[5])

    def data(self, name: str) -> bytes:
        return self.section_data(self.by_name[name])

    def symbol(self, table_index: int, symbol_index: int) -> tuple:
        key = table_index, symbol_index
        if key not in self._symbols:
            if not 0 <= table_index < len(self.sections):
                raise ValueError('ELF symbol-table index is invalid')
            table = self.sections[table_index]
            if table[1] != 2 or table[9] != 16 or (symbol_index + 1) * 16 > table[5]:
                raise ValueError('ELF symbol entry is invalid')
            if table[6] >= len(self.sections):
                raise ValueError('ELF symbol string table is invalid')
            if table[6] not in self._strings:
                self._strings[table[6]] = self.section_data(self.sections[table[6]])
            strings = self._strings[table[6]]
            row = struct.unpack('>IIIBBH', self.read(table[4] + symbol_index * 16, 16))
            name = self.string(strings, row[0])
            section = self.names[row[5]] if row[5] < len(self.names) else row[5]
            if not name and row[3] & 15 == 3 and isinstance(section, str):
                name = section  # STT_SECTION symbols often omit st_name.
            self._symbols[key] = name, row[1], (name, row[3], row[4], section)
        return self._symbols[key]

    def relocations(self, name: str) -> list[Relocation]:
        index = self.names.index(name)
        tables = [s for s in self.sections if s[1] == 9 and s[7] == index]
        if len(tables) != 1 or tables[0][9] != 8 or tables[0][5] % 8:
            raise ValueError('Expected one emitted REL table for ' + name)
        table = tables[0]
        raw = self.section_data(table)
        base, size = self.by_name[name][3], self.by_name[name][5]
        rows = []
        for i in range(0, len(raw), 8):
            address, info = struct.unpack_from('>II', raw, i)
            offset, kind = address - base, info & 255
            if offset < 0 or offset % 4 or offset + 4 > size or kind not in TYPES:
                raise ValueError('Unsupported or out-of-bounds MIPS relocation')
            symbol, value, identity = self.symbol(table[6], info >> 8)
            rows.append(Relocation(offset, kind, symbol, value, identity))
        return rows

    def close(self) -> None:
        self.file.close()


def verify_relocated_bytes(original: bytes, actual: bytes, old: list[Relocation],
                           new: list[Relocation]) -> dict:
    """Check relocation arithmetic, including signed LO16 carry into HI16."""
    if len(original) != len(actual) or len(old) != len(new):
        raise ValueError('Relocated segment size or relocation count changed')
    if [(r.offset, r.kind, r.symbol, r.identity) for r in old] != [
            (r.offset, r.kind, r.symbol, r.identity) for r in new]:
        raise ValueError('Emitted relocation topology changed')
    expected = bytearray(original)
    pending = {}
    seen = set()
    changed = []

    def write(row: Relocation, value: int):
        before = struct.unpack_from('>I', original, row.offset)[0]
        mask = MASKS[row.kind]
        word = (before & ~mask) | (value & mask)
        struct.pack_into('>I', expected, row.offset, word)

    for a, b in zip(old, new):
        if a.kind not in TYPES or a.offset < 0 or a.offset % 4 or a.offset + 4 > len(original):
            raise ValueError('Unsupported or out-of-bounds MIPS relocation')
        if a.offset in seen:
            raise ValueError('Multiple relocations for one word require a separate policy')
        seen.add(a.offset)
        word = struct.unpack_from('>I', original, a.offset)[0]
        delta = b.symbol_value - a.symbol_value
        key = a.symbol, a.identity
        if a.kind == 2:
            write(a, (word + delta) & 0xFFFFFFFF)
        elif a.kind == 4:
            if delta % 4 or (a.symbol_value >> 28) != (b.symbol_value >> 28):
                raise ValueError('Unsupported pseudodirect jump relocation range')
            write(a, (((word & 0x03FFFFFF) << 2) + delta) >> 2)
        elif a.kind == 5:
            pending.setdefault(key, []).append((a, delta))
        else:
            write(a, word + delta)
            low = word & 0xFFFF
            signed_low = low - 0x10000 if low & 0x8000 else low
            for high, high_delta in pending.pop(key, []):
                if high_delta != delta:
                    raise ValueError('HI16 and LO16 symbol deltas disagree')
                hi_word = struct.unpack_from('>I', original, high.offset)[0]
                value = ((hi_word & 0xFFFF) << 16) + signed_low + delta
                write(high, (value + 0x8000) >> 16)
        if original[a.offset:a.offset + 4] != actual[a.offset:a.offset + 4]:
            changed.append({'offset': a.offset, 'type': TYPES[a.kind], 'symbol': a.symbol,
                            'old_symbol_value': a.symbol_value, 'new_symbol_value': b.symbol_value})
    for rows in pending.values():
        for row, delta in rows:
            if delta:
                raise ValueError('Moved HI16 symbol has no matching LO16')
            write(row, struct.unpack_from('>I', original, row.offset)[0])
    if bytes(expected) != actual:
        offsets = [i for i, (a, b) in enumerate(zip(expected, actual)) if a != b]
        raise ValueError('ROM differs from exact emitted MIPS relocations at byte ' + hex(offsets[0]))
    return {'relocations_checked': len(old), 'changed_words': changed,
            'all_non_relocation_bits_identical': True, 'all_relocation_values_match': True}


class RelocationVerifier:
    """Reuse one pair of ELF readers across boot, overlays and scene files."""
    def __init__(self, source_tree: Path, target_tree: Path):
        self.source, self.target = source_tree.resolve(), target_tree.resolve()
        for tree in (self.source, self.target):
            head = subprocess.check_output(['git', '-C', str(tree), 'rev-parse', 'HEAD'], text=True).strip()
            if head != REVISION:
                raise ValueError('Linked segment tree has the wrong pinned revision')
        dirty = subprocess.check_output(['git', '-C', str(self.source), 'status', '--porcelain', '--untracked-files=no'], text=True)
        if dirty:
            raise ValueError('Pristine source has tracked changes')
        self.old = Elf32BE(self.source / ELF_NAME)
        try:
            self.new = Elf32BE(self.target / ELF_NAME)
        except Exception:
            self.old.close()
            raise
        self._identity = {}

    def unchanged_inputs(self, section_name: str) -> dict:
        segment = section_name.removeprefix('..')
        if section_name != '..' + segment or re.fullmatch(r'[A-Za-z0-9_]+', segment) is None:
            raise ValueError('Unexpected linked ROM section name')
        if segment not in self._identity:
            relative = BUILD / 'segments' / segment
            linker = Path(str(relative) + '.ld')
            partial = Path(str(relative) + '.plf')
            a = (self.source / linker).read_bytes()
            b = (self.target / linker).read_bytes()
            if a != b:
                raise ValueError('Linked segment input linker script changed: ' + segment)
            objects = sorted(set(re.findall(r'(?m)^\s*(build/[^\s()]+\.o)\(', a.decode('ascii'))))
            if not objects:
                raise ValueError('Linked segment has no identified object inputs')
            hashes = {}
            for name in (str(linker), str(partial), *objects):
                left, right = self.source / name, self.target / name
                if not left.resolve().is_relative_to(self.source) or not right.resolve().is_relative_to(self.target):
                    raise ValueError('Linked object escapes its independent tree')
                if left.is_symlink() or right.is_symlink() or left.read_bytes() != right.read_bytes():
                    raise ValueError('Linked segment intermediate input changed: ' + name)
                hashes[name] = _sha(left.read_bytes())
            self._identity[segment] = {'segment': segment, 'objects_checked': len(objects),
                                       'all_intermediate_inputs_byte_identical': True,
                                       'input_sha256': hashes}
        return self._identity[segment]

    def verify(self, section_name: str, original: bytes, actual: bytes) -> dict:
        proof = self.unchanged_inputs(section_name)
        if self.old.data(section_name) != original or self.new.data(section_name) != actual:
            raise ValueError('ROM segment bytes differ from the emitted ELF section: ' + section_name)
        result = verify_relocated_bytes(original, actual, self.old.relocations(section_name),
                                        self.new.relocations(section_name))
        return {'section': section_name, 'original_sha256': _sha(original),
                'actual_sha256': _sha(actual), **proof, **result}

    def close(self):
        self.old.close()
        self.new.close()


def verify_boot_relocations(source_tree: Path, target_tree: Path, original: bytes, actual: bytes) -> dict:
    verifier = RelocationVerifier(source_tree, target_tree)
    try:
        return verifier.verify('..boot', original, actual)
    finally:
        verifier.close()
