"""BPS1 patch creation and application without ROM-specific assumptions.

The format is specified in byuu's public-domain BPS specification, mirrored at
https://github.com/Alcaro/Flips/blob/master/bps_spec.md . Creation uses the
SourceRead and TargetRead actions; application supports all four BPS actions.
CRC32 detects accidental corruption, not malicious modification.
"""

from __future__ import annotations

import struct
import zlib


MAX_FILE_SIZE = 128 * 1024 * 1024


class BpsError(ValueError):
    """An invalid, incompatible, or excessively large BPS patch."""


def _encode_number(value: int) -> bytes:
    if value < 0:
        raise BpsError("BPS numbers must be nonnegative")
    encoded = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if not value:
            encoded.append(byte | 0x80)
            return bytes(encoded)
        encoded.append(byte)
        value -= 1


class _Reader:
    def __init__(self, patch: bytes, end: int):
        self.patch = patch
        self.position = 4
        self.end = end

    def read(self, length: int) -> bytes:
        if length < 0 or length > self.end - self.position:
            raise BpsError("Truncated BPS data")
        result = self.patch[self.position : self.position + length]
        self.position += length
        return result

    def number(self) -> int:
        result, shift = 0, 1
        # BPS itself permits arbitrary-size integers. This application limits
        # them to 64 bits so a malicious patch cannot create enormous integers.
        for _ in range(10):
            byte = self.read(1)[0]
            result += (byte & 0x7F) * shift
            if result > 0xFFFFFFFFFFFFFFFF:
                raise BpsError("BPS number exceeds 64 bits")
            if byte & 0x80:
                return result
            shift <<= 7
            result += shift
        raise BpsError("BPS number exceeds 64 bits")


def _check_sizes(source_size: int, target_size: int) -> None:
    if source_size > MAX_FILE_SIZE or target_size > MAX_FILE_SIZE:
        raise BpsError("Source and target must be at most 128 MiB")


def create_patch(source: bytes, target: bytes, metadata: bytes = b"") -> bytes:
    """Create a portable BPS patch, preserving the exact source byte order.

    This linear encoder favors a small, auditable implementation over optimal
    patch size. It does not validate that a target ROM will boot or is translated.
    """
    _check_sizes(len(source), len(target))
    patch = bytearray(b"BPS1")
    for value in (len(source), len(target), len(metadata)):
        patch.extend(_encode_number(value))
    patch.extend(metadata)

    position = 0
    while position < len(target):
        start = position
        same = position < len(source) and source[position] == target[position]
        position += 1
        while position < len(target):
            matches = position < len(source) and source[position] == target[position]
            if matches != same:
                break
            position += 1
        action = 0 if same else 1
        patch.extend(_encode_number(((position - start - 1) << 2) | action))
        if not same:
            patch.extend(target[start:position])

    patch.extend(struct.pack("<II", zlib.crc32(source), zlib.crc32(target)))
    patch.extend(struct.pack("<I", zlib.crc32(patch)))
    return bytes(patch)


def apply_patch(source: bytes, patch: bytes) -> bytes:
    """Apply BPS1 with source, target, and patch CRC checks and strict bounds.

    Files over 128 MiB are rejected before allocating output. No file is written
    by this function, so failed validation never leaves a partial ROM on disk.
    """
    if len(patch) < 19 or patch[:4] != b"BPS1":
        raise BpsError("Not a BPS1 patch or header is truncated")
    source_crc, target_crc, patch_crc = struct.unpack("<III", patch[-12:])
    if zlib.crc32(patch[:-4]) != patch_crc:
        raise BpsError("BPS patch CRC32 mismatch")

    reader = _Reader(patch, len(patch) - 12)
    source_size, target_size, metadata_size = (reader.number() for _ in range(3))
    _check_sizes(source_size, target_size)
    if source_size != len(source):
        raise BpsError("Source size does not match the patch")
    if zlib.crc32(source) != source_crc:
        raise BpsError("Source CRC32 does not match the patch")
    reader.read(metadata_size)

    target = bytearray()
    source_relative, target_relative = 0, 0
    while reader.position < reader.end:
        instruction = reader.number()
        action, length = instruction & 3, (instruction >> 2) + 1
        if length > target_size - len(target):
            raise BpsError("BPS action exceeds declared target size")
        if action == 0:  # SourceRead: absolute output position.
            start = len(target)
            if length > len(source) - start:
                raise BpsError("SourceRead exceeds source bounds")
            target.extend(source[start : start + length])
        elif action == 1:  # TargetRead: literal patch data.
            target.extend(reader.read(length))
        else:
            offset = reader.number()
            delta = -(offset >> 1) if offset & 1 else offset >> 1
            if action == 2:
                source_relative += delta
                if source_relative < 0 or length > len(source) - source_relative:
                    raise BpsError("SourceCopy exceeds source bounds")
                target.extend(source[source_relative : source_relative + length])
                source_relative += length
            else:
                target_relative += delta
                if not 0 <= target_relative < len(target):
                    raise BpsError("TargetCopy refers to unwritten target bytes")
                # Overlap is valid. Copy only bytes that exist at each step;
                # each extension can supply additional bytes for the next one.
                remaining = length
                while remaining:
                    count = min(remaining, len(target) - target_relative)
                    target.extend(target[target_relative : target_relative + count])
                    target_relative += count
                    remaining -= count

    if len(target) != target_size:
        raise BpsError("BPS actions do not produce the declared target size")
    if zlib.crc32(target) != target_crc:
        raise BpsError("Target CRC32 does not match the patch")
    return bytes(target)
