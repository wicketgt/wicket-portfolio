#!/usr/bin/env python3
"""
Arcade Scoreboard server (home / Pi / PC side).

Stdlib-only Python 3.11+: HTTP API + SQLite + static web leaderboard.
No pip installs needed. Run:

    python3 score_server.py --port 8765

Environment:
    SCOREBOARD_HOST        bind address (default 0.0.0.0)
    SCOREBOARD_PORT        port (default 8765)
    SCOREBOARD_DB          sqlite path (default scores.db next to this file)
    CABINET_TOKEN          shared secret the cabinet must send to write/pull.
                           If unset, writes are open (dev only - warn at boot).
    ADMIN_TOKEN            if set, export/delete need this instead of cabinet token.

API:
    GET  /api/health
    GET  /api/games
    GET  /api/leaderboard?game=&system=&limit=&offset=
    GET  /api/recent?limit=
    GET  /api/players?q=&limit=
    GET  /api/pull?since=<server_seq>&limit=        (cabinet token)
    POST /api/scores                                (cabinet token) single
    POST /api/scores/bulk {"scores":[...]}          (cabinet token, idempotent by id)
    GET  /api/export?format=json|csv                (admin/cabinet token)
    DELETE /api/scores/<id>                         (admin token)
    GET  /                                          web leaderboard
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
WEB_DIR = HERE / "web"
FIELDS = ("id", "initials", "character", "game", "system", "emulator",
          "score", "score_raw", "source", "cabinet_id", "played_at", "score_order")

_lock = threading.Lock()
_events = threading.Condition()  # SSE subscribers (web leaderboard live updates)


def notify_event():
    with _events:
        _events.notify_all()


def clean_order(value) -> str:
    return "asc" if str(value or "").lower() == "asc" else "desc"
_db_path: Path = HERE / "scores.db"
_cabinet_token = ""
_admin_token = ""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextlib.contextmanager
def db_conn(write=False):
    if write:
        _lock.acquire()
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
        if write:
            _lock.release()


def init_db() -> None:
    with db_conn(write=True) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS scores (
                server_seq  INTEGER PRIMARY KEY AUTOINCREMENT,
                id          TEXT UNIQUE NOT NULL,
                initials    TEXT NOT NULL DEFAULT '',
                character   TEXT NOT NULL DEFAULT '',
                game        TEXT NOT NULL,
                system      TEXT NOT NULL DEFAULT '',
                emulator    TEXT NOT NULL DEFAULT '',
                score       INTEGER NOT NULL,
                score_raw   TEXT,
                source      TEXT NOT NULL DEFAULT 'manual',
                score_order TEXT NOT NULL DEFAULT 'desc',
                cabinet_id  TEXT NOT NULL DEFAULT '',
                played_at   TEXT,
                created_at  TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_scores_game_score
                ON scores(game, system, score DESC);
            CREATE INDEX IF NOT EXISTS idx_scores_created ON scores(created_at DESC);
            """
        )
        # migrate DBs created before score_order existed
        existing = {r[1] for r in conn.execute("PRAGMA table_info(scores)")}
        if "score_order" not in existing:
            conn.execute("ALTER TABLE scores ADD COLUMN score_order TEXT NOT NULL DEFAULT 'desc'")
            conn.commit()


def _clean_str(value, max_len: int, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).replace("\x00", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text[:max_len]


def normalize_score(payload) -> dict:
    """Validate/clean one score dict from a cabinet. Raises ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("score must be an object")
    game = _clean_str(payload.get("game"), 200)
    if not game:
        raise ValueError("game is required")
    score = payload.get("score")
    if isinstance(score, bool) or score is None:
        raise ValueError("score must be an integer")
    try:
        score_int = int(score) if not isinstance(score, str) else int(score.replace(",", "").strip())
    except (TypeError, ValueError):
        raise ValueError("score must be an integer") from None
    if not (-10**15 <= score_int <= 10**15):
        raise ValueError("score out of range")
    initials = _clean_str(payload.get("initials"), 16).upper()
    score_raw = payload.get("score_raw")
    return {
        "id": _clean_str(payload.get("id"), 64) or uuid.uuid4().hex,
        "initials": initials,
        "character": _clean_str(payload.get("character"), 32),
        "game": game,
        "system": _clean_str(payload.get("system"), 100),
        "emulator": _clean_str(payload.get("emulator"), 100),
        "score": score_int,
        "score_raw": (str(score_raw)[:100] if score_raw is not None else None),
        "source": _clean_str(payload.get("source"), 64, "manual") or "manual",
        "cabinet_id": _clean_str(payload.get("cabinet_id"), 64),
        "played_at": _clean_str(payload.get("played_at"), 64) or now_iso(),
        "score_order": clean_order(payload.get("score_order")),
    }


def insert_score(conn, row: dict) -> bool:
    """True if inserted, False if the id already existed (idempotent retry)."""
    cols = ", ".join(FIELDS)
    marks = ", ".join("?" for _ in FIELDS)
    cur = conn.execute(
        f"INSERT OR IGNORE INTO scores ({cols}) VALUES ({marks})",
        [row[k] for k in FIELDS],
    )
    return cur.rowcount == 1


def row_to_dict(row) -> dict:
    data = {k: row[k] for k in FIELDS}
    data["server_seq"] = row["server_seq"]
    data["created_at"] = row["created_at"]
    return data


def token_ok(handler, expected: str) -> bool:
    if not expected:
        return True
    given = handler.headers.get("X-API-Token", "")
    auth = handler.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        given = auth[7:].strip()
    return secrets.compare_digest(given, expected)


def any_token_ok(handler) -> bool:
    return token_ok(handler, _cabinet_token) or (_admin_token and token_ok(handler, _admin_token))


def clamp_int(value, default, lo, hi):
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return default


class Handler(BaseHTTPRequestHandler):
    server_version = "ArcadeScoreboard/1.0"

    # -- helpers ---------------------------------------------------------
    def log_message(self, fmt, *args):  # keep console quiet-ish
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Token, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status, message):
        self.send_json({"error": message}, status)

    def read_json(self):
        length = clamp_int(self.headers.get("Content-Length"), 0, 0, 5_000_000)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def query(self):
        return {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}

    def serve_events(self):
        """SSE stream: the web leaderboard subscribes and re-renders live."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        try:
            self.wfile.write(b'event: ready\ndata: {"ok": true}\n\n')
            self.wfile.flush()
            while True:
                with _events:
                    notified = _events.wait(timeout=25)
                payload = b'data: {"type": "update"}\n\n' if notified else b": ping\n\n"
                self.wfile.write(payload)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    # -- routing ---------------------------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Token, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        q = self.query()
        try:
            if path == "/api/health":
                with db_conn() as conn:
                    row = conn.execute(
                        "SELECT COUNT(*) AS scores, "
                        "COUNT(DISTINCT game) AS games, "
                        "COUNT(DISTINCT initials || '|' || character) AS players "
                        "FROM scores").fetchone()
                self.send_json({"ok": True, "scores": row["scores"], "games": row["games"],
                                "players": row["players"], "time": now_iso()})
            elif path == "/api/events":
                self.serve_events()
            elif path == "/api/games":
                with db_conn() as conn:
                    rows = conn.execute(
                        """
                        SELECT game, system,
                               COUNT(*) AS plays,
                               CASE WHEN (SELECT score_order FROM scores s2
                                          WHERE s2.game = scores.game AND s2.system = scores.system
                                          ORDER BY s2.server_seq ASC LIMIT 1) = 'asc'
                                    THEN MIN(score) ELSE MAX(score) END AS top_score,
                               COALESCE((SELECT score_order FROM scores s2
                                          WHERE s2.game = scores.game AND s2.system = scores.system
                                          ORDER BY s2.server_seq ASC LIMIT 1), 'desc') AS score_order
                        FROM scores GROUP BY game, system
                        ORDER BY plays DESC, game ASC
                        """
                    ).fetchall()
                self.send_json([dict(r) for r in rows])
            elif path == "/api/leaderboard":
                limit = clamp_int(q.get("limit"), 50, 1, 500)
                offset = clamp_int(q.get("offset"), 0, 0, 100000)
                where, params = [], []
                if q.get("game"):
                    where.append("game = ?"); params.append(q["game"])
                if q.get("system"):
                    where.append("system = ?"); params.append(q["system"])
                clause = (" WHERE " + " AND ".join(where)) if where else ""
                with db_conn() as conn:
                    direction = "DESC"
                    if q.get("game"):
                        first = conn.execute(
                            f"SELECT score_order FROM scores{clause} ORDER BY server_seq ASC LIMIT 1",
                            params).fetchone()
                        if first and first[0] == "asc":
                            direction = "ASC"
                    rows = conn.execute(
                        f"SELECT * FROM scores{clause} ORDER BY score {direction}, played_at ASC, server_seq ASC LIMIT ? OFFSET ?",
                        params + [limit, offset],
                    ).fetchall()
                self.send_json([row_to_dict(r) for r in rows])
            elif path == "/api/recent":
                limit = clamp_int(q.get("limit"), 50, 1, 500)
                with db_conn() as conn:
                    rows = conn.execute(
                        "SELECT * FROM scores ORDER BY server_seq DESC LIMIT ?", (limit,)
                    ).fetchall()
                self.send_json([row_to_dict(r) for r in rows])
            elif path == "/api/players":
                limit = clamp_int(q.get("limit"), 50, 1, 500)
                search = f"%{q.get('q', '')}%" if q.get("q") else None
                sql = """
                    SELECT initials, character, COUNT(*) AS plays,
                           COUNT(DISTINCT game) AS games, MAX(score) AS best_score,
                           MAX(created_at) AS last_played
                    FROM scores
                """
                params = []
                if search:
                    sql += " WHERE initials LIKE ? OR character LIKE ?"
                    params = [search, search]
                sql += " GROUP BY initials, character ORDER BY plays DESC, last_played DESC LIMIT ?"
                with db_conn() as conn:
                    rows = conn.execute(sql, params + [limit]).fetchall()
                self.send_json([dict(r) for r in rows])
            elif path == "/api/pull":
                if not any_token_ok(self):
                    return self.send_error_json(401, "bad or missing cabinet token")
                since = clamp_int(q.get("since"), 0, 0, 10**15)
                limit = clamp_int(q.get("limit"), 500, 1, 1000)
                with db_conn() as conn:
                    rows = conn.execute(
                        "SELECT * FROM scores WHERE server_seq > ? ORDER BY server_seq ASC LIMIT ?",
                        (since, limit),
                    ).fetchall()
                out = [row_to_dict(r) for r in rows]
                self.send_json({"rows": out, "next_since": out[-1]["server_seq"] if out else since})
            elif path == "/api/export":
                if _admin_token:
                    allowed = token_ok(self, _admin_token)
                else:
                    allowed = any_token_ok(self)
                if not allowed:
                    return self.send_error_json(401, "bad or missing token")
                fmt = (q.get("format") or "json").lower()
                with db_conn() as conn:
                    rows = [row_to_dict(r) for r in
                            conn.execute("SELECT * FROM scores ORDER BY server_seq ASC")]
                if fmt == "csv":
                    buf = io.StringIO()
                    writer = csv.DictWriter(buf, fieldnames=list(FIELDS) + ["server_seq", "created_at"])
                    writer.writeheader(); writer.writerows(rows)
                    body = buf.getvalue().encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Content-Disposition", 'attachment; filename="arcade-scores.csv"')
                    self.end_headers(); self.wfile.write(body)
                else:
                    self.send_json(rows)
            elif path.startswith("/api/"):
                self.send_error_json(404, "unknown api route")
            else:
                self.serve_static(path)
        except BrokenPipeError:
            pass
        except Exception as exc:  # keep server alive, tell client
            self.send_error_json(500, f"server error: {exc}")

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/scores", "/api/scores/bulk"):
            return self.send_error_json(404, "unknown api route")
        if not token_ok(self, _cabinet_token):
            return self.send_error_json(401, "bad or missing cabinet token")
        try:
            payload = self.read_json()
        except Exception:
            return self.send_error_json(400, "invalid JSON body")
        items = payload.get("scores") if isinstance(payload, dict) else payload
        if path == "/api/scores":
            items = [payload]
        if not isinstance(items, list) or not items:
            return self.send_error_json(400, "expected a score object or {\"scores\":[...]}")
        if len(items) > 500:
            return self.send_error_json(400, "batch too large (max 500)")
        accepted, duplicates, rejected = [], [], []
        with db_conn(write=True) as conn:
            for item in items:
                try:
                    row = normalize_score(item)
                except ValueError as exc:
                    rejected.append({"id": (item or {}).get("id") if isinstance(item, dict) else None,
                                     "error": str(exc)})
                    continue
                if insert_score(conn, row):
                    accepted.append(row["id"])
                else:
                    duplicates.append(row["id"])
            conn.commit()
        if accepted:
            notify_event()
        self.send_json({"accepted": accepted, "duplicates": duplicates, "rejected": rejected},
                       201 if accepted else 200)

    def do_DELETE(self):
        path = urlparse(self.path).path
        match = re.fullmatch(r"/api/scores/([^/]+)", path)
        if not match:
            return self.send_error_json(404, "unknown api route")
        expected = _admin_token or _cabinet_token
        if not token_ok(self, expected):
            return self.send_error_json(401, "bad or missing token")
        score_id = unquote(match.group(1))
        with db_conn(write=True) as conn:
            cur = conn.execute("DELETE FROM scores WHERE id = ?", (score_id,))
            deleted = cur.rowcount
            conn.commit()
        if deleted:
            notify_event()
            self.send_json({"deleted": score_id})
        else:
            self.send_error_json(404, "score not found")

    def serve_static(self, path: str):
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        if rel in ("style.css", "app.js", "favicon.ico"):
            target = (WEB_DIR / rel)
        elif rel.startswith("static/"):
            target = (WEB_DIR / rel[len("static/"):])
        else:
            target = (WEB_DIR / rel)
        try:
            resolved = target.resolve()
            if WEB_DIR.resolve() not in resolved.parents and resolved != WEB_DIR.resolve():
                return self.send_error_json(403, "forbidden")
            if not resolved.is_file():
                # SPA-ish fallback: unknown paths get the index page
                resolved = WEB_DIR / "index.html"
        except Exception:
            return self.send_error_json(400, "bad path")
        types = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8", ".ico": "image/x-icon"}
        body = resolved.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", types.get(resolved.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)


def main(argv=None):
    global _db_path, _cabinet_token, _admin_token
    parser = argparse.ArgumentParser(description="Arcade Scoreboard server")
    parser.add_argument("--host", default=os.environ.get("SCOREBOARD_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("SCOREBOARD_PORT", "8765")))
    parser.add_argument("--db", default=os.environ.get("SCOREBOARD_DB", str(HERE / "scores.db")))
    parser.add_argument("--cabinet-token", default=os.environ.get("CABINET_TOKEN", ""))
    parser.add_argument("--admin-token", default=os.environ.get("ADMIN_TOKEN", ""))
    args = parser.parse_args(argv)
    _db_path = Path(args.db).expanduser()
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    _cabinet_token = args.cabinet_token
    _admin_token = args.admin_token
    init_db()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Arcade Scoreboard on http://{args.host}:{args.port}  db={_db_path}", flush=True)
    if not _cabinet_token:
        print("WARNING: CABINET_TOKEN not set - writes are OPEN to anyone who can reach this port.", flush=True)
        print("         Set one before exposing this beyond your LAN/Tailscale.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
