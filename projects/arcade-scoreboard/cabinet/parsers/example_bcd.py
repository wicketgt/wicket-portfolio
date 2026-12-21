#!/usr/bin/env python3
"""
TEMPLATE parser - copy this file, rename it, adapt the offsets.

Example: a game keeps its hi-score as 3 BCD bytes at offset 0x40 in an
NVRAM file: bytes 01 23 40 read back as score 12340.

Find your game's layout by playing, hex-dumping the save file, changing
the score in-game, and diffing what changed.

Wire it up in config.json:

    {"type": "python", "module": "parsers.example_bcd", "function": "parse_file",
     "game": "Example Game", "system": "arcade", "emulator": "FBNeo",
     "file": "~/.config/retroarch/saves/example.srm",
     "min_score": 1, "max_score": 999999}
"""
from __future__ import annotations

from pathlib import Path

from .base import decode_bcd

SCORE_OFFSET = 0x40   # <-- TODO: find the real offset for your game
SCORE_LENGTH = 3      # <-- TODO: number of BCD bytes


def parse_file(path: str):
    data = Path(path).read_bytes()
    if len(data) < SCORE_OFFSET + SCORE_LENGTH:
        return None
    return decode_bcd(data[SCORE_OFFSET:SCORE_OFFSET + SCORE_LENGTH])
