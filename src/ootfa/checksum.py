"""Original implementation of the N64 CIC-6105 header checksum algorithm.

This is a cartridge-format checksum, not cryptographic authenticity checking.
Only the one-MiB region [0x1000, 0x101000) and CIC-specific lookup words enter
the calculation. Changes elsewhere require a separate full-image hash.
"""

from __future__ import annotations

import struct
import zlib

from .rom import normalize_rom


CIC6105_BOOTCODE_CRC32 = 0x98BC2C86
CHECKSUM_START = 0x1000
CHECKSUM_END = 0x101000
_MASK = 0xFFFFFFFF
_SEED_6105 = 0xDF26F436


class ChecksumError(ValueError):
    """An image is malformed or its bootcode does not identify CIC-6105."""


def _require_normalized_image(data: bytes) -> None:
    if len(data) < CHECKSUM_END:
        raise ChecksumError("CIC-6105 checksum requires at least 0x101000 bytes")
    if data[:4] != b"\x80\x37\x12\x40":
        raise ChecksumError("Checksum calculation requires normalized big-endian z64 bytes")


def _require_cic6105(data: bytes) -> None:
    boot_crc = zlib.crc32(data[0x40:0x1000]) & _MASK
    if boot_crc != CIC6105_BOOTCODE_CRC32:
        raise ChecksumError(
            f"Unsupported or modified IPL3 bootcode CRC32 {boot_crc:08x}; "
            f"expected CIC-6105 {CIC6105_BOOTCODE_CRC32:08x}"
        )


def calculate_crc6105(normalized_rom: bytes, *, verify_cic: bool = True) -> tuple[int, int]:
    """Calculate CRC1/CRC2 from a normalized image, checking CIC-6105 by default.

    ``verify_cic=False`` is intended only for synthetic test vectors and format
    research. Public verification/fixing operations always check bootcode and
    do not expose this bypass. No file or input buffer is modified.
    """
    _require_normalized_image(normalized_rom)
    if verify_cic:
        _require_cic6105(normalized_rom)
    carry = total = parity = rotated_total = mixed = boot_total = _SEED_6105
    lookup = struct.unpack_from(">64I", normalized_rom, 0x750)
    words = struct.iter_unpack(">I", memoryview(normalized_rom)[CHECKSUM_START:CHECKSUM_END])
    for index, (word,) in enumerate(words):
        added = total + word
        if added > _MASK:
            carry = (carry + 1) & _MASK
        total = added & _MASK
        parity ^= word
        shift = word & 31
        rotated = ((word << shift) | (word >> ((32 - shift) & 31))) & _MASK
        rotated_total = (rotated_total + rotated) & _MASK
        mixed ^= rotated if mixed > word else total ^ word
        boot_total = (boot_total + (lookup[index & 63] ^ word)) & _MASK
    return total ^ carry ^ parity, rotated_total ^ mixed ^ boot_total


def verify_crc6105(data: bytes) -> bool:
    """Normalize a supported byte order and compare both stored header CRCs.

    Malformed images and unknown/non-6105 bootcode raise an error rather than
    being silently interpreted using the wrong CIC algorithm. A supported image
    with mismatching header checksum returns False.
    """
    normalized = normalize_rom(data)
    calculated = calculate_crc6105(normalized)
    return struct.unpack_from(">II", normalized, 0x10) == calculated


def fix_crc6105(data: bytes) -> bytes:
    """Return a separate big-endian image with corrected CRC1/CRC2 only.

    Refuses unknown/non-6105 bootcode. Input data is preserved, and all normalized
    bytes outside [0x10, 0x18) remain identical. This neither fixes application
    bugs nor proves that the resulting image is bootable in an emulator.
    """
    normalized = normalize_rom(data)
    crc1, crc2 = calculate_crc6105(normalized)
    result = bytearray(normalized)
    struct.pack_into(">II", result, 0x10, crc1, crc2)
    return bytes(result)
