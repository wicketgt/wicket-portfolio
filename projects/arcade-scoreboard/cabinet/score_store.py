#!/usr/bin/env python3
"""
Local score store for the cabinet (SQLite WAL).

The cabinet is the source of truth while it is at the showcase:
every score is written here FIRST (works with no Wi-Fi at all),
then sync_client pushes unsynced rows to the home server and
pulls down everyone else's scores for the local leaderboard.

Stdlib only.
"""
from __future__ import annotations

import contextlib
import os
import re
import xml.etree.ElementTree as ET
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ("id", "initials", "character", "game", "system", "emulator",
          "score", "score_raw", "source", "cabinet_id", "played_at", "score_order")


def clean_order(value) -> str:
    return "asc" if str(value or "").lower() == "asc" else "desc"


def ensure_columns(conn, table, columns: dict):
    """Add missing columns to an existing DB (pre-upgrade databases)."""
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    for name, ddl in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(value, max_len, default=""):
    if value is None:
        return default
    text = re.sub(r"\s+", " ", str(value).replace("\x00", " ").strip())
    return text[:max_len]


class ScoreStore:
    def __init__(self, db_path):
        self.path = str(Path(db_path).expanduser())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init()

    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    @contextlib.contextmanager
    def _db(self):
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextlib.contextmanager
    def _locked_db(self):
        with self._lock:
            conn = self._connect()
            try:
                yield conn
            finally:
                conn.close()

    def _init(self):
        with self._locked_db() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS scores (
                    id TEXT PRIMARY KEY,
                    initials TEXT NOT NULL DEFAULT '',
                    character TEXT NOT NULL DEFAULT '',
                    game TEXT NOT NULL,
                    system TEXT NOT NULL DEFAULT '',
                    emulator TEXT NOT NULL DEFAULT '',
                    score INTEGER NOT NULL,
                    score_raw TEXT,
                    source TEXT NOT NULL DEFAULT 'manual',
                    cabinet_id TEXT NOT NULL DEFAULT '',
                    played_at TEXT,
                    score_order TEXT NOT NULL DEFAULT 'desc',
                    synced INTEGER NOT NULL DEFAULT 0,
                    server_seq INTEGER
                );
                CREATE INDEX IF NOT EXISTS idx_local_game_score
                    ON scores(game, system, score DESC);
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY, value TEXT
                );
                CREATE TABLE IF NOT EXISTS pending_imports (
                    id TEXT PRIMARY KEY,
                    fingerprint TEXT UNIQUE NOT NULL,
                    game TEXT NOT NULL,
                    system TEXT NOT NULL DEFAULT '',
                    emulator TEXT NOT NULL DEFAULT '',
                    score INTEGER NOT NULL,
                    score_raw TEXT,
                    source TEXT NOT NULL DEFAULT 'parser',
                    score_order TEXT NOT NULL DEFAULT 'desc',
                    source_file TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending',
                    detected_at TEXT NOT NULL DEFAULT (datetime('now'))
                );
                """
            )
            # migrate DBs created before score_order existed
            ensure_columns(conn, "scores", {"score_order": "TEXT NOT NULL DEFAULT 'desc'"})
            ensure_columns(conn, "pending_imports", {"score_order": "TEXT NOT NULL DEFAULT 'desc'"})
            conn.commit()

    # -- scores ----------------------------------------------------------
    def add_score(self, payload: dict, synced: bool = False) -> str:
        row = {
            "id": clean(payload.get("id"), 64) or uuid.uuid4().hex,
            "initials": clean(payload.get("initials"), 16).upper(),
            "character": clean(payload.get("character"), 32),
            "game": clean(payload.get("game"), 200),
            "system": clean(payload.get("system"), 100),
            "emulator": clean(payload.get("emulator"), 100),
            "score": int(payload["score"]),
            "score_raw": (str(payload["score_raw"])[:100] if payload.get("score_raw") is not None else None),
            "source": clean(payload.get("source"), 64, "manual") or "manual",
            "cabinet_id": clean(payload.get("cabinet_id"), 64),
            "played_at": clean(payload.get("played_at"), 64) or now_iso(),
            "score_order": clean_order(payload.get("score_order")),
        }
        if not row["game"]:
            raise ValueError("game is required")
        cols = ", ".join(FIELDS)
        marks = ", ".join("?" for _ in FIELDS)
        with self._locked_db() as conn:
            conn.execute(f"INSERT OR IGNORE INTO scores ({cols}, synced) VALUES ({marks}, ?)",
                         [row[k] for k in FIELDS] + [1 if synced else 0])
            conn.commit()
        if row["initials"] or row["character"]:
            self.set_meta("last_identity", f"{row['initials']}|{row['character']}")
        return row["id"]

    def unsynced(self, limit=500):
        with self._db() as conn:
            rows = conn.execute(
                "SELECT * FROM scores WHERE synced=0 ORDER BY played_at ASC LIMIT ?",
                (limit,)).fetchall()
        return [self._row(r) for r in rows]

    def mark_synced(self, ids, server_seq=None):
        if not ids:
            return
        with self._locked_db() as conn:
            for sid in ids:
                if server_seq and sid in server_seq:
                    conn.execute("UPDATE scores SET synced=1, server_seq=? WHERE id=?",
                                 (server_seq[sid], sid))
                else:
                    conn.execute("UPDATE scores SET synced=1 WHERE id=?", (sid,))
            conn.commit()

    def upsert_pulled(self, row: dict):
        """A score that came FROM the server: insert if new, else refresh seq/synced."""
        data = {k: row.get(k) for k in FIELDS if k in row}
        data.setdefault("id", row.get("id"))
        with self._locked_db() as conn:
            cur = conn.execute("SELECT id FROM scores WHERE id=?", (data["id"],))
            if cur.fetchone():
                conn.execute("UPDATE scores SET synced=1, server_seq=? WHERE id=?",
                             (row.get("server_seq"), data["id"]))
            else:
                payload = dict(data)
                payload["score"] = int(data.get("score", 0))
                cols = ", ".join(FIELDS)
                marks = ", ".join("?" for _ in FIELDS)
                conn.execute(
                    f"INSERT OR IGNORE INTO scores ({cols}, synced, server_seq) VALUES ({marks}, 1, ?)",
                    [payload.get(k) for k in FIELDS] + [row.get("server_seq")])
            conn.commit()

    def top_scores(self, game=None, system=None, limit=10, offset=0):
        where, params = [], []
        if game:
            where.append("game=?"); params.append(game)
        if system:
            where.append("system=?"); params.append(system)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        with self._db() as conn:
            direction = "DESC"
            if game:
                first = conn.execute(
                    f"SELECT score_order FROM scores{clause} ORDER BY rowid ASC LIMIT 1",
                    params).fetchone()
                if first and first[0] == "asc":
                    direction = "ASC"
            rows = conn.execute(
                f"SELECT * FROM scores{clause} ORDER BY score {direction}, played_at ASC LIMIT ? OFFSET ?",
                params + [limit, offset]).fetchall()
        return [self._row(r) for r in rows]

    def games(self):
        """Distinct games that have scores, most played first."""
        with self._db() as conn:
            rows = conn.execute(
                """
                SELECT game, system, COUNT(*) AS plays, MAX(score) AS top_score
                FROM scores GROUP BY game, system ORDER BY plays DESC, game ASC
                """).fetchall()
        return [dict(r) for r in rows]

    def last_players(self, limit=5):
        """Most recent distinct identities (initials+character), newest first.
        Powers the cabinet's 'who's playing?' quick-pick for returning players."""
        with self._db() as conn:
            rows = conn.execute(
                """
                SELECT initials, character, MAX(played_at) AS last_at, COUNT(*) AS plays
                FROM scores
                WHERE initials <> '' OR character <> ''
                GROUP BY initials, character
                ORDER BY last_at DESC, plays DESC
                LIMIT ?
                """, (limit,)).fetchall()
        return [dict(r) for r in rows]

    def recent(self, limit=10):
        with self._db() as conn:
            rows = conn.execute(
                "SELECT * FROM scores ORDER BY played_at DESC, rowid DESC LIMIT ?",
                (limit,)).fetchall()
        return [self._row(r) for r in rows]

    def counts(self):
        with self._db() as conn:
            total = conn.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
            pending = conn.execute("SELECT COUNT(*) FROM scores WHERE synced=0").fetchone()[0]
        return {"total": total, "unsynced": pending}

    # -- meta ------------------------------------------------------------
    def get_meta(self, key, default=None):
        with self._db() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set_meta(self, key, value):
        with self._locked_db() as conn:
            conn.execute("INSERT INTO meta(key,value) VALUES(?,?) "
                         "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                         (key, str(value)))
            conn.commit()

    # -- pending auto-imports ---------------------------------------------
    def add_pending(self, payload: dict) -> bool:
        """True if genuinely new. Fingerprint dedupes repeat scans of same save."""
        fingerprint = payload.get("fingerprint") or "|".join([
            clean(payload.get("source_file"), 500),
            str(payload.get("fingerprint_suffix", "")),
            str(payload.get("score", "")),
        ])
        with self._locked_db() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO pending_imports
                    (id, fingerprint, game, system, emulator, score, score_raw,
                     source, score_order, source_file)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                (uuid.uuid4().hex, fingerprint, clean(payload.get("game"), 200),
                 clean(payload.get("system"), 100), clean(payload.get("emulator"), 100),
                 int(payload["score"]),
                 (str(payload["score_raw"])[:100] if payload.get("score_raw") is not None else None),
                 clean(payload.get("source"), 64, "parser"), clean_order(payload.get("score_order")),
                 clean(payload.get("source_file"), 500)))
            conn.commit()
            return cur.rowcount == 1

    def pending_list(self):
        with self._db() as conn:
            rows = conn.execute(
                "SELECT * FROM pending_imports WHERE status='pending' "
                "ORDER BY detected_at ASC").fetchall()
        return [dict(r) for r in rows]

    def pending_count(self):
        with self._db() as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM pending_imports WHERE status='pending'").fetchone()[0]

    def resolve_pending(self, pending_id, status):
        with self._locked_db() as conn:
            conn.execute("UPDATE pending_imports SET status=? WHERE id=?", (status, pending_id))
            conn.commit()

    @staticmethod
    def _row(row):
        data = {k: row[k] for k in FIELDS}
        data["synced"] = bool(row["synced"])
        data["server_seq"] = row["server_seq"]
        return data


# -- ROM folder scanning (so players pick a game without a keyboard) -----
SKIP_EXTS = {".txt", ".md", ".nfo", ".xml", ".png", ".jpg", ".jpeg", ".json", ".ini"}


def prettify_game_name(filename: str) -> str:
    stem = Path(filename).stem
    stem = re.sub(r"[\[\(][^\]\)]*[\]\)]", " ", stem)          # drop [tags] (regions)
    stem = stem.replace("_", " ").replace("-", " ")
    stem = re.sub(r"\s+", " ", stem).strip(" .")
    return stem.title() if stem else Path(filename).stem


def gamelist_names(base: Path) -> dict:
    """ES-DE display names from <roms>/<system>/gamelist.xml: {basename.lower(): name}."""
    names = {}
    xml_path = base / "gamelist.xml"
    if not xml_path.is_file():
        return names
    try:
        root = ET.parse(str(xml_path)).getroot()
    except Exception:
        return names
    for game in root.iter("game"):
        path_el = game.find("path")
        name_el = game.find("name")
        if path_el is not None and name_el is not None and path_el.text and name_el.text:
            names[Path(path_el.text.strip()).name.lower()] = name_el.text.strip()
    return names


def scan_rom_games(rom_dirs: dict) -> list:
    """rom_dirs: {system_name: folder}. Returns [{game, system, emulator:''}].

    Display names come from ES-DE's gamelist.xml when present (so a MAME
    set's `pacman.zip` shows as its proper title), else the filename."""
    games, seen = [], set()
    for system, folder in (rom_dirs or {}).items():
        base = Path(folder).expanduser()
        if not base.is_dir():
            continue
        display_names = gamelist_names(base)
        try:
            entries = sorted(base.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for entry in entries:
            # files and per-game folders (disc-based systems use folders)
            if entry.name.startswith("."):
                continue
            if not entry.is_dir() and entry.suffix.lower() in SKIP_EXTS:
                continue
            game = display_names.get(entry.name.lower()) or prettify_game_name(entry.name)
            key = (game.lower(), system.lower())
            if game and key not in seen:
                seen.add(key)
                games.append({"game": game, "system": system, "emulator": ""})
    games.sort(key=lambda g: (g["system"].lower(), g["game"].lower()))
    return games
