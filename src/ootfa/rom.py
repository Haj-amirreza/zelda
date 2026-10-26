"""Read user-supplied N64 images without distributing game data.

NTSC 1.0 layout facts were checked against zeldaret/oot at
14759abf9abb4295de142cdc1452998630ea70fb, specifically
baseroms/ntsc-1.0/{config.yml,segments.csv,checksum-US-compressed.md5}.
The implementations here are original, bounded readers, not a game renderer.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import struct


US_NTSC_10_MD5 = "5bd1fe107bf8106b2ab6650abecd54d6"
DMA_TABLE_OFFSET = 0x7430
CODE_DMA_INDEX = 27
FONT_DMA_INDEX = 21
ENGLISH_DMA_INDEX = 22
ENGLISH_TABLE_CODE_OFFSET = 0x8010EA8C - 0x800110A0
MAX_IMAGE_SIZE = 64 * 1024 * 1024
_MAGIC_ORDERS = {
    b"\x80\x37\x12\x40": "z64",
    b"\x37\x80\x40\x12": "v64",
    b"\x40\x12\x37\x80": "n64",
}


class RomError(ValueError):
    """An image is malformed or unsupported for the requested operation."""


def normalize_rom(data: bytes) -> bytes:
    """Return big-endian bytes for a z64, v64, or n64 image.

    The magic is detected from bytes, never the filename. This only establishes
    a plausible N64 header; it does not identify a game or validate its checksum.
    """
    if len(data) < 0x40:
        raise RomError("N64 image is shorter than its 64-byte header")
    if len(data) > MAX_IMAGE_SIZE:
        raise RomError("N64 image exceeds the supported 64 MiB limit")
    if len(data) % 4:
        raise RomError("N64 image size must be a multiple of four bytes")
    order = _MAGIC_ORDERS.get(data[:4])
    if order is None:
        raise RomError("Unrecognized N64 byte-order magic")
    if order == "z64":
        return bytes(data)
    result = bytearray(len(data))
    if order == "v64":
        result[0::2], result[1::2] = data[1::2], data[0::2]
    else:
        result[0::4], result[1::4] = data[3::4], data[2::4]
        result[2::4], result[3::4] = data[1::4], data[0::4]
    return bytes(result)


def inspect_rom(data: bytes) -> dict:
    """Report header metadata and normalized hashes without altering the image.

    ``supported_original`` is true only for the known original compressed USA
    NTSC 1.0 image. Header titles and region bytes alone never establish support.
    """
    normalized = normalize_rom(data)
    md5 = hashlib.md5(normalized).hexdigest()
    supported = md5 == US_NTSC_10_MD5
    return {
        "input_byte_order": _MAGIC_ORDERS[data[:4]],
        "size": len(normalized),
        "title": normalized[0x20:0x34].decode("ascii", errors="replace").rstrip(" \x00"),
        "game_code": normalized[0x3B:0x3F].decode("ascii", errors="replace"),
        "region": chr(normalized[0x3E]),
        "region_byte": normalized[0x3E],
        "revision": normalized[0x3F],
        "header_crc1": normalized[0x10:0x14].hex(),
        "header_crc2": normalized[0x14:0x18].hex(),
        "md5": md5,
        "sha1": hashlib.sha1(normalized).hexdigest(),
        "sha256": hashlib.sha256(normalized).hexdigest(),
        "supported_original": supported,
        "supported_version": "ntsc-1.0-us" if supported else None,
    }


def decompress_yaz0(data: bytes, expected_size: int | None = None) -> bytes:
    """Decode one Yaz0 stream, rejecting truncated or out-of-bounds commands.

    Alignment bytes after the completed stream are permitted. Declared output
    is bounded to 64 MiB before allocating, including when no expected size is
    supplied. Backreferences may overlap, as required by Yaz0.
    """
    if len(data) < 16 or data[:4] != b"Yaz0":
        raise RomError("Missing or truncated Yaz0 header")
    size = struct.unpack_from(">I", data, 4)[0]
    if size > MAX_IMAGE_SIZE:
        raise RomError("Yaz0 declared size exceeds 64 MiB")
    if expected_size is not None and size != expected_size:
        raise RomError("Yaz0 declared size disagrees with DMA entry")
    output = bytearray()
    pos = 16

    def take() -> int:
        nonlocal pos
        if pos >= len(data):
            raise RomError("Truncated Yaz0 stream")
        value = data[pos]
        pos += 1
        return value

    while len(output) < size:
        flags = take()
        for shift in range(7, -1, -1):
            if len(output) == size:
                break
            if flags & (1 << shift):
                output.append(take())
                continue
            first, second = take(), take()
            distance = ((first & 15) << 8 | second) + 1
            count = first >> 4
            count = take() + 0x12 if count == 0 else count + 2
            if distance > len(output):
                raise RomError("Yaz0 backreference precedes output")
            if len(output) + count > size:
                raise RomError("Yaz0 backreference exceeds declared output size")
            for _ in range(count):
                output.append(output[-distance])
    return bytes(output)


@dataclass(frozen=True)
class DmaEntry:
    vrom_start: int
    vrom_end: int
    rom_start: int
    rom_end: int

    @property
    def size(self) -> int:
        return self.vrom_end - self.vrom_start

    @property
    def is_syms(self) -> bool:
        return self.rom_start == self.rom_end == 0xFFFFFFFF

    @property
    def is_compressed(self) -> bool:
        return not self.is_syms and self.rom_end != 0


def read_dma_table(data: bytes, offset: int = DMA_TABLE_OFFSET, *, max_entries: int = 8192) -> list[DmaEntry]:
    """Read a normalized image's zero-terminated DMA table with bounded scans.

    Entries are validated against both physical input and the 64 MiB virtual
    image limit. Symbol-only entries are retained; they do not reference a
    compressed physical file.
    """
    if offset < 0 or max_entries <= 0:
        raise RomError("Invalid DMA table offset or entry limit")
    entries = []
    for index in range(max_entries + 1):
        pos = offset + index * 16
        if pos + 16 > len(data):
            raise RomError("DMA table has no complete terminator before end of image")
        fields = struct.unpack_from(">IIII", data, pos)
        if fields == (0, 0, 0, 0):
            return entries
        if index == max_entries:
            raise RomError("DMA table exceeds entry limit")
        entry = DmaEntry(*fields)
        _validate_dma_entry(data, entry)
        entries.append(entry)
    raise AssertionError("Unreachable DMA parser state")


def _validate_dma_entry(data: bytes, entry: DmaEntry) -> None:
    if not (0 <= entry.vrom_start <= entry.vrom_end <= MAX_IMAGE_SIZE):
        raise RomError("DMA virtual range is reversed or exceeds 64 MiB")
    if entry.is_syms:
        return
    if 0xFFFFFFFF in (entry.rom_start, entry.rom_end):
        raise RomError("Invalid mixed symbol-only DMA marker")
    end = entry.rom_end if entry.is_compressed else entry.rom_start + entry.size
    if not (0 <= entry.rom_start <= end <= len(data)):
        raise RomError("DMA physical range is reversed or outside image")


def extract_dma_file(data: bytes, entry: DmaEntry) -> bytes:
    """Extract/decompress one DMA file from a normalized input image.

    Symbol-only entries are represented by their documented zero-filled range.
    """
    _validate_dma_entry(data, entry)
    if entry.is_syms:
        return bytes(entry.size)
    if entry.is_compressed:
        return decompress_yaz0(data[entry.rom_start:entry.rom_end], entry.size)
    return data[entry.rom_start:entry.rom_start + entry.size]


def decompress_rom(data: bytes, dma_offset: int = DMA_TABLE_OFFSET) -> bytes:
    """Return an uncompressed *analysis image* with physical offsets = VROM.

    The DMA table is rewritten after all files are copied. Symbol-only markers
    are preserved and skipped. Output is padded to 0x1000 bytes. The N64 header
    CRC is intentionally NOT recalculated, so this output is not claimed to be
    a bootable or correctly checksummed game ROM. Use it for local inspection.
    """
    normalized = normalize_rom(data)
    entries = read_dma_table(normalized, dma_offset)
    if not entries:
        raise RomError("Cannot decompress an empty DMA table")
    output_size = (max(entry.vrom_end for entry in entries) + 0xFFF) & ~0xFFF
    if dma_offset + (len(entries) + 1) * 16 > output_size:
        raise RomError("DMA table does not fit decompressed image")
    result = bytearray(output_size)
    for entry in entries:
        if not entry.is_syms:
            result[entry.vrom_start:entry.vrom_end] = extract_dma_file(normalized, entry)
    for index, entry in enumerate(entries):
        physical_start = 0xFFFFFFFF if entry.is_syms else entry.vrom_start
        physical_end = 0xFFFFFFFF if entry.is_syms else 0
        struct.pack_into(">IIII", result, dma_offset + index * 16,
                         entry.vrom_start, entry.vrom_end, physical_start, physical_end)
    result[dma_offset + len(entries) * 16:dma_offset + (len(entries) + 1) * 16] = bytes(16)
    return bytes(result)


def parse_message_table(code: bytes, message_data: bytes, table_offset: int = ENGLISH_TABLE_CODE_OFFSET) -> list[dict]:
    """Parse an English 8-byte message table; retain every raw byte and control.

    Messages are bounded by the next segmented pointer, with the final message
    ending at the end of its DMA file. The returned hex therefore includes any
    alignment padding. No game text is embedded in this implementation.
    """
    if table_offset < 0:
        raise RomError("Negative message table offset")
    entries = []
    seen = set()
    for index in range(8193):
        pos = table_offset + index * 8
        if pos + 8 > len(code):
            raise RomError("Message table is truncated or has no terminator")
        text_id, info, address = struct.unpack_from(">HBxI", code, pos)
        if text_id == 0xFFFF:
            break
        if index == 8192:
            raise RomError("Message table exceeds entry limit")
        if text_id in seen:
            raise RomError("Message table contains duplicate ids")
        if address >> 24 != 7:
            raise RomError("English message pointer does not use segment 7")
        start = address & 0xFFFFFF
        if start > len(message_data) or (entries and start < entries[-1][2]):
            raise RomError("Message offsets are reversed or outside text file")
        entries.append((text_id, info, start))
        seen.add(text_id)
    else:
        raise RomError("Message table exceeds entry limit")
    result = []
    for index, (text_id, info, start) in enumerate(entries):
        end = entries[index + 1][2] if index + 1 < len(entries) else len(message_data)
        result.append({
            "id": f"0x{text_id:04X}",
            "box_type": info >> 4,
            "box_position": info & 15,
            "data_hex": message_data[start:end].hex(),
        })
    return result


def extract_english_messages(data: bytes) -> list[dict]:
    """Extract raw English messages from the exact supported original USA ROM.

    Other versions, modified images, and decompressed images are refused rather
    than risking interpreting unrelated offsets as the message table.
    """
    normalized = normalize_rom(data)
    if hashlib.md5(normalized).hexdigest() != US_NTSC_10_MD5:
        raise RomError("Extraction requires original USA NTSC 1.0 ROM, normalized MD5 " + US_NTSC_10_MD5)
    entries = read_dma_table(normalized)
    if len(entries) <= CODE_DMA_INDEX:
        raise RomError("Supported ROM is missing expected DMA files")
    return parse_message_table(
        extract_dma_file(normalized, entries[CODE_DMA_INDEX]),
        extract_dma_file(normalized, entries[ENGLISH_DMA_INDEX]),
    )
