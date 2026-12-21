# 05 · Arcade scoreboard (software project)

**Python project · Dec 2026 · Status: code + tests in this repo**
Code: [`projects/arcade-scoreboard/`](../projects/arcade-scoreboard/)
(see its README for architecture, install, and protocols)

## What it is
A score-sync system for an arcade cabinet: a cabinet client
that imports emulator save files and syncs scores, a
token-authenticated Python score server, and a web UI.

## What I built
- Cabinet-side client (sync, save-file parsers, UI logic)
- Server with token-authenticated write/pull/export/delete APIs
- Web frontend for viewing scores
- systemd service units + install scripts for cabinet and server
- Automated test suite (`tests/test_all.py`)

Tokens are generated per-install; everything committed uses
placeholder/example values only.

## Skills evidenced
Python (HTTP server/client, parsers) · REST-style APIs ·
token auth · systemd units · shell installers · automated tests
