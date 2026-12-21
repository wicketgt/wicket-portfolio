"""Per-game score parsers.

Copy example_bcd.py for a game whose save format doesn't fit the generic
encodings in auto_import.py, adapt parse_file(), then reference it from
config.json:

    {"type": "python", "module": "parsers.mygame", "function": "parse_file",
     "game": "My Game", "system": "arcade", "file": "/path/to/save.dat"}
"""
