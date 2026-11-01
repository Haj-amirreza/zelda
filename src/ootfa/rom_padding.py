"""Remove only proven trailing padding from a verified USA1.0-derived OoT ROM.

The upstream compressor rounds to8MiB and fills unused bytes with address%256.
Crossing32MiB can therefore add nearly8MiB even when actual assets grow little.
This helper preserves the entire referenced physical prefix and header checksum;
it does not compress/rewrite game data or establish emulator compatibility.
"""
from __future__ import annotations

import hashlib
import re

from .checksum import CHECKSUM_END, verify_crc6105
from .rom import DMA_TABLE_OFFSET, normalize_rom, read_dma_table


class PaddingError(ValueError):
    """A source identity, DMA boundary, checksum or padding proof failed."""


def _padding_kind(data: bytes, start: int) -> str:
    tail = memoryview(data)[start:]
    if not tail:
        return 'empty'
    if not any(tail):
        return 'zero'
    pattern = bytes(range(256))
    # Check bounded chunks with absolute-address phase; not only the first
    # bytes or a trim suffix. Any unknown byte after the last DMA refuses.
    for offset in range(start, len(data), 65536):
        count = min(65536, len(data) - offset)
        phase = offset & 255
        expected = (pattern * ((phase + count + 255) // 256))[phase:phase + count]
        if data[offset:offset + count] != expected:
            raise PaddingError('Trailing bytes are not all zero or the compressor address-byte ramp')
    return 'address-byte-ramp'


def trim_oot_rom_padding(data: bytes, *, expected_sha256: str,
                         alignment: int = 0x10000) -> tuple[bytes, dict]:
    """Return a separate smaller z64 image and evidence, never modifying input.

    The caller must supply the SHA256 from its verified build record. Supported
    inputs retain the original USA1.0 header identity and CIC6105 IPL3 checksum.
    All DMA physical ranges and their zero terminator are validated first. Every
    byte after the last referenced file must match one complete known padding
    pattern. Nothing before that boundary changes. The default output size is a
    multiple of64KiB, not the upstream compressor's8MiB.

    A newly sized ROM still requires a real emulator test and a new BPS/manifest;
    never replace a previously delivered artifact or reuse its old output hash.
    """
    if not isinstance(expected_sha256, str) or re.fullmatch(r'[0-9a-f]{64}', expected_sha256) is None:
        raise PaddingError('Supply the lowercase SHA256 from the verified source build record')
    if (isinstance(alignment, bool) or not isinstance(alignment, int) or
            alignment < 16 or alignment > 0x800000 or alignment & (alignment - 1)):
        raise PaddingError('Padding alignment must be a power of two between16bytes and8MiB')
    data = bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_sha256:
        raise PaddingError('Source ROM differs from the pinned verified-build SHA256')
    if data[:4] != b'\x80\x37\x12\x40':
        raise PaddingError('Only a normalized big-endian z64 source is supported')
    normalize_rom(data)  # size/magic/alignment bounds; no byte-order conversion
    if data[0x3B:0x40] != b'CZLE\x00':
        raise PaddingError('Expected the preserved original USA NTSC1.0 game identity')
    if not verify_crc6105(data):
        raise PaddingError('Source CIC6105 checksum does not match its header')
    entries = read_dma_table(data)
    physical = [e.rom_end if e.is_compressed else e.rom_start + e.size
                for e in entries if not e.is_syms]
    if not physical:
        raise PaddingError('No physical DMA files establish a safe padding boundary')
    end = max(physical)
    metadata_end = max(CHECKSUM_END, DMA_TABLE_OFFSET + (len(entries) + 1) * 16)
    if end < metadata_end:
        raise PaddingError('DMA boundary excludes the checksum region or table terminator')
    kind = _padding_kind(data, end)
    target = min(len(data), (end + alignment - 1) & -alignment)
    result = data[:target]
    if read_dma_table(result) != entries or not verify_crc6105(result):
        raise PaddingError('Trim changed DMA availability or CIC6105 verification')
    return result, {
        'format': 'ootfa-verified-padding-trim-v1',
        'source_bytes': len(data), 'target_bytes': len(result),
        'source_sha256': digest, 'target_sha256': hashlib.sha256(result).hexdigest(),
        'dma_entries': len(entries), 'last_physical_dma_end': end,
        'padding_pattern': kind, 'original_padding_bytes': len(data) - end,
        'remaining_padding_bytes': len(result) - end, 'removed_bytes': len(data) - len(result),
        'alignment': alignment, 'referenced_prefix_byte_identical': True,
        'header_crc_unchanged': True, 'crc6105_verified': True,
        'emulator_validation_required': True,
    }
