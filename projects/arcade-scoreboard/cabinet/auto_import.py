#!/usr/bin/env python3
"""
Auto-import scores from emulator save files (emulator-agnostic watcher).

Honest scope: there is no universal way to read every game's score -
each game stores it differently. This watcher supports the common shapes
so you only write a tiny parser when a game needs one, and the manual
joystick entry in arcade_ui.py always works as fallback for everything else.

Importer types (config "importers" list):
  encoded  binary save/NVRAM slice:
             {"type":"encoded", "encoding":"u32le"|"u24be"|"u16le"|"u8"|
              "u64le"|"ascii"|"bcd", "offset":123, "length":4}
  regex    text file (hiscore.txt etc):
             {"type":"regex", "pattern":"(?m)^SCORE\\\\s+(\\\\d+)"}
  python   your own function parse_file(path) -> int|None:
             {"type":"python", "module":"parsers.example_bcd", "function":"parse_file"}

Common fields: game, system, emulator, file, enabled (default true),
min_score / max_score sanity range (out-of-range reads are ignored).

How to find a game's offset/encoding: play, note score, inspect the save
file (~/.config/retroarch/saves/*.srm, MAME nvram/, Dolphin saves...) with
a hex editor, change score in game, diff the bytes that changed.
"""
from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

_INT_ENCODINGS = {
    "u8": (1, "little"), "u16le": (2, "little"), "u16be": (2, "big"),
    "u24le": (3, "little"), "u24be": (3, "big"),
    "u32le": (4, "little"), "u32be": (4, "big"),
    "u64le": (8, "little"), "u64be": (8, "big"),
}


def decode_bcd(data: bytes):
    digits = []
    for byte in data:
        hi, lo = byte >> 4, byte & 0x0F
        if hi > 9 or lo > 9:
            return None
        digits += [str(hi), str(lo)]
    text = "".join(digits).lstrip("0")
    return int(text) if text else 0


def decode_encoded(data: bytes, encoding: str, offset: int = 0, length=None):
    """Slice + decode. Returns int or None."""
    encoding = (encoding or "u32le").lower()
    if offset < 0 or offset > len(data):
        return None
    if encoding in _INT_ENCODINGS:
        size, byteorder = _INT_ENCODINGS[encoding]
        chunk = data[offset:offset + (length or size)]
        if len(chunk) < size:
            return None
        return int.from_bytes(chunk[:size], byteorder)
    if encoding == "ascii":
        chunk = data[offset:offset + length] if length else data[offset:]
        match = re.search(rb"-?\d[\d,]*", chunk)
        return int(match.group(0).replace(b",", b"")) if match else None
    if encoding == "bcd":
        size = length or 4
        chunk = data[offset:offset + size]
        return decode_bcd(chunk) if len(chunk) == size else None
    raise ValueError(f"unknown encoding: {encoding}")


def parse_importer_file(spec: dict, path: Path):
    itype = spec.get("type", "encoded")
    if itype == "python":
        module = importlib.import_module(spec["module"])
        fn = getattr(module, spec.get("function", "parse_file"))
        result = fn(str(path))
        return int(result) if result is not None else None
    data = path.read_bytes()
    if itype == "regex":
        text = data.decode("utf-8", errors="ignore")
        match = re.search(spec["pattern"], text)
        return int(match.group(1).replace(",", "")) if match else None
    if itype == "encoded":
        return decode_encoded(data, spec.get("encoding", "u32le"),
                              int(spec.get("offset", 0)),
                              int(spec["length"]) if spec.get("length") else None)
    raise ValueError(f"unknown importer type: {itype}")


def scan_importers(config: dict, store) -> int:
    """Scan configured save files; queue new finds as pending_imports.

    Returns number of NEW pending scores. The player still confirms
    initials/character on the cabinet UI before anything is recorded -
    a changed save file never silently writes a score.
    """
    new_count = 0
    for spec in config.get("importers", []) or []:
        if not spec.get("enabled", True):
            continue
        raw_file = spec.get("file", "")
        if not raw_file:
            continue
        path = Path(raw_file).expanduser()
        if not path.is_file():
            continue
        try:
            stat = path.stat()
            score = parse_importer_file(spec, path)
        except Exception as exc:
            print(f"importer {spec.get('game','?')}: {exc}", flush=True)
            continue
        if score is None:
            continue
        if score < int(spec.get("min_score", 0)) :
            continue
        if spec.get("max_score") is not None and score > int(spec["max_score"]):
            continue
        if not spec.get("allow_zero", False) and score == 0:
            continue
        added = store.add_pending({
            "game": spec.get("game") or path.stem,
            "system": spec.get("system", ""),
            "emulator": spec.get("emulator", ""),
            "score": score,
            "score_raw": str(score),
            "source": f"parser:{spec.get('type','encoded')}",
            "score_order": spec.get("score_order", "desc"),
            "source_file": str(path),
            "fingerprint_suffix": f"{stat.st_mtime_ns}:{stat.st_size}",
        })
        if added:
            new_count += 1
    return new_count
