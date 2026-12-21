#!/usr/bin/env python3
"""
Cabinet -> home server sync (stdlib only).

Local-first: scores are saved on the cabinet immediately and this pushes
them whenever the home server is reachable (venue Wi-Fi, Tailscale, LAN).
If the venue has no internet, pushes just retry later - nothing is lost.

Run standalone (systemd service), or let arcade_ui.py run it in a thread:

    python3 sync_client.py --config config.json          # loop forever
    python3 sync_client.py --config config.json --once   # one pass, then exit
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_store import ScoreStore  # noqa: E402

HERE = Path(__file__).resolve().parent

DEFAULT_CONFIG = {
    "cabinet_id": "cabinet-01",
    "server_url": "http://127.0.0.1:8765",
    "api_token": "",
    "database": "scores_local.db",
    "sync_interval_seconds": 15,
    "import_scan_seconds": 30,
}


def load_config(path=None) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    cfg_path = Path(path).expanduser() if path else HERE / "config.json"
    if cfg_path.is_file():
        with open(cfg_path, "r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        if isinstance(loaded, dict):
            cfg.update(loaded)
    token = os.environ.get("SCOREBOARD_TOKEN") or cfg.get("api_token", "")
    cfg["api_token"] = token
    cfg["_config_path"] = str(cfg_path)
    return cfg


def resolve_db_path(cfg) -> Path:
    db = Path(cfg.get("database", "scores_local.db")).expanduser()
    if db.is_absolute():
        return db
    base = Path(cfg["_config_path"]).expanduser().parent if cfg.get("_config_path") else HERE
    return base / db


class SyncClient:
    def __init__(self, store: ScoreStore, server_url: str, token: str = "", timeout=10):
        self.store = store
        self.base = server_url.rstrip("/")
        self.token = token or ""
        self.timeout = timeout
        self.last_error = ""
        self.online = False

    def _request(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("X-API-Token", self.token)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def push_once(self, batch=500) -> dict:
        result = {"pushed": 0, "duplicates": 0, "rejected": 0}
        rows = self.store.unsynced(limit=batch)
        if not rows:
            return result
        payload = {"scores": [{k: r[k] for k in
                                ("id", "initials", "character", "game", "system", "emulator",
                                 "score", "score_raw", "source", "cabinet_id", "played_at",
                                 "score_order")}
                               for r in rows]}
        resp = self._request("POST", "/api/scores/bulk", payload)
        self.store.mark_synced(resp.get("accepted", []))
        self.store.mark_synced(resp.get("duplicates", []))  # server already has them: done
        rejected = resp.get("rejected", [])
        if rejected:
            print(f"sync: {len(rejected)} rejected by server: {rejected[:3]}", flush=True)
        result["pushed"] = len(resp.get("accepted", []))
        result["duplicates"] = len(resp.get("duplicates", []))
        result["rejected"] = len(rejected)
        return result

    def pull_once(self, batch=1000) -> int:
        since = int(self.store.get_meta("last_pull_seq", "0") or 0)
        pulled = 0
        while True:
            resp = self._request("GET", f"/api/pull?since={since}&limit={batch}")
            rows = resp.get("rows", [])
            for row in rows:
                self.store.upsert_pulled(row)
            pulled += len(rows)
            since = int(resp.get("next_since", since))
            self.store.set_meta("last_pull_seq", since)
            if len(rows) < batch:
                break
        return pulled

    def sync_once(self) -> dict:
        try:
            pushed = self.push_once()
            pulled = self.pull_once()
            self.online = True
            self.last_error = ""
            return {"online": True, "pushed": pushed["pushed"],
                    "duplicates": pushed["duplicates"], "rejected": pushed["rejected"],
                    "pulled": pulled}
        except (urllib.error.URLError, urllib.error.HTTPError, OSError,
                ValueError, json.JSONDecodeError) as exc:
            self.online = False
            self.last_error = str(exc)
            return {"online": False, "pushed": 0, "duplicates": 0, "rejected": 0,
                    "pulled": 0, "error": str(exc)}


def run_loop(cfg, stop_event=None):
    store = ScoreStore(resolve_db_path(cfg))
    client = SyncClient(store, cfg.get("server_url", DEFAULT_CONFIG["server_url"]),
                        cfg.get("api_token", ""))
    interval = max(3, int(cfg.get("sync_interval_seconds", 15)))
    import_every = max(5, int(cfg.get("import_scan_seconds", 30)))
    last_import = 0.0
    # optional auto-import of emulator save files (never lets sync die)
    try:
        import auto_import
    except Exception:
        auto_import = None
    while True:
        if stop_event is not None and stop_event.is_set():
            break
        now = time.time()
        if auto_import is not None and now - last_import >= import_every:
            last_import = now
            try:
                new = auto_import.scan_importers(cfg, store)
                if new:
                    print(f"auto-import: {new} new score(s) detected", flush=True)
            except Exception as exc:
                print(f"auto-import error: {exc}", flush=True)
        result = client.sync_once()
        if result["online"] and (result["pushed"] or result["pulled"] or result["rejected"]):
            print(f"sync: pushed={result['pushed']} pulled={result['pulled']} "
                  f"rejected={result['rejected']}", flush=True)
        elif not result["online"]:
            print(f"sync: server unreachable ({result.get('error','')}) - will retry", flush=True)
        if stop_event is not None:
            stop_event.wait(interval)
        else:
            time.sleep(interval)
    return client


def main(argv=None):
    parser = argparse.ArgumentParser(description="Arcade Scoreboard cabinet sync")
    parser.add_argument("--config", default=None)
    parser.add_argument("--once", action="store_true", help="one sync pass then exit")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    store = ScoreStore(resolve_db_path(cfg))
    client = SyncClient(store, cfg["server_url"], cfg.get("api_token", ""))
    if args.once:
        result = client.sync_once()
        print(json.dumps(result, indent=2))
        return 0 if result["online"] else 1
    print(f"scoreboard sync -> {cfg['server_url']} (every {cfg.get('sync_interval_seconds', 15)}s)", flush=True)
    run_loop(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
