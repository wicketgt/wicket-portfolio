#!/usr/bin/env python3
"""
Merge the Scoreboard system into ES-DE's custom_systems/es_systems.xml.

Extracted from install-cabinet.sh so the merge (backup + idempotent
re-runs + create-if-missing) is unit-testable. Stdlib only.

Usage: python3 esde_merge.py <path-to-es_systems.xml>
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

SNIPPET = """    <system>
        <name>scoreboard</name>
        <fullname>Scoreboard</fullname>
        <path>%ROMPATH%/scoreboard</path>
        <extension>.sh .SH</extension>
        <command label="Scoreboard">%EMULATOR_OS-SHELL% "%ROM%"</command>
        <platform>arcade</platform>
    </system>
"""


def merge(path) -> str:
    """Returns a status message. Raises ValueError on a malformed target."""
    path = Path(path)
    if path.exists() and "<name>scoreboard</name>" in path.read_text(encoding="utf-8", errors="ignore"):
        return f"ES-DE system already present in {path} - leaving it alone"
    if path.exists():
        backup = path.with_suffix(".xml.bak-" + datetime.datetime.now().strftime("%Y%m%d%H%M%S"))
        backup.write_bytes(path.read_bytes())
        text = path.read_text(encoding="utf-8", errors="ignore")
        idx = text.rfind("</systemList>")
        if idx == -1:
            raise ValueError(f"no </systemList> in {path} - add the snippet from es-de/scoreboard_system.xml manually")
        path.write_text(text[:idx] + SNIPPET + text[idx:], encoding="utf-8")
        return f"Added Scoreboard system to {path} (backup: {backup})"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('<?xml version="1.0"?>\n<systemList>\n' + SNIPPET + "</systemList>\n", encoding="utf-8")
    return f"Created {path} with the Scoreboard system"


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python3 esde_merge.py <es_systems.xml>", file=sys.stderr)
        return 2
    try:
        print(merge(args[0]))
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
