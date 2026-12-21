"""Helpers for writing a per-game parser. parse_file(path) -> int | None."""
from __future__ import annotations


def decode_bcd(data: bytes):
    """0x00 0x12 0x34 -> 1234. None if any nibble is not 0-9."""
    digits = []
    for byte in data:
        hi, lo = byte >> 4, byte & 0x0F
        if hi > 9 or lo > 9:
            return None
        digits += [str(hi), str(lo)]
    text = "".join(digits).lstrip("0")
    return int(text) if text else 0


def u16le(data: bytes, offset: int):
    return int.from_bytes(data[offset:offset + 2], "little")


def u32le(data: bytes, offset: int):
    return int.from_bytes(data[offset:offset + 4], "little")


def u32be(data: bytes, offset: int):
    return int.from_bytes(data[offset:offset + 4], "big")
