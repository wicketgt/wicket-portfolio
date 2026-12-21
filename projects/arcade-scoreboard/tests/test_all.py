#!/usr/bin/env python3
"""Offline test suite: stdlib only.  Run:  python -m unittest discover -s tests -v"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cabinet"))
sys.path.insert(0, str(ROOT / "server"))

from score_store import ScoreStore, prettify_game_name, scan_rom_games  # noqa: E402
from ui_logic import (  # noqa: E402
    CHARACTERS, GridPicker, InitialsEditor, MenuList, ScoreEditor,
    player_display_name,
)
import auto_import  # noqa: E402
from parsers.example_bcd import parse_file as bcd_parse_file  # noqa: E402


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]; s.close(); return port


class TestUiLogic(unittest.TestCase):
    def test_initials_cycle_wraps(self):
        ed = InitialsEditor(3)
        self.assertEqual(ed.text(), "AAA")
        ed.cycle(-1)
        self.assertEqual(ed.current, " ")  # wrapped past A to blank
        ed.cycle(1)
        self.assertEqual(ed.current, "A")
        for _ in range(3):
            ed.cycle(1)
        self.assertEqual(ed.current, "D")

    def test_initials_advance_and_move_edges(self):
        ed = InitialsEditor(3, initial="ACE")
        self.assertTrue(ed.advance()); self.assertEqual(ed.cursor, 1)
        self.assertTrue(ed.advance()); self.assertEqual(ed.cursor, 2)
        self.assertFalse(ed.advance())
        self.assertFalse(ed.move(1))
        self.assertTrue(ed.move(-1))
        self.assertEqual(ed.text(), "ACE")

    def test_score_editor(self):
        ed = ScoreEditor()
        self.assertEqual(ed.value(), 0)
        ed.cycle(1); ed.cycle(1)          # "2"
        self.assertTrue(ed.append_digit())  # "20"
        ed.append_digit()                   # "200"
        ed.cycle(2)                         # "202"
        ed.append_digit(); ed.cycle(3)      # "2023"
        self.assertEqual(ed.value(), 2023)
        ed.backspace()
        self.assertEqual(ed.value(), 202)
        ed.backspace(); ed.backspace(); ed.backspace()
        self.assertEqual(ed.value(), 0)

    def test_initials_clear(self):
        ed = InitialsEditor(3, initial="ACE")
        ed.clear()
        self.assertEqual(ed.text(), "")
        self.assertEqual(ed.display(), "· · ·")

    def test_score_editor_initial(self):
        self.assertEqual(ScoreEditor(initial=1500).value(), 1500)

    def test_grid_and_menu_wrap(self):
        g = GridPicker(len(CHARACTERS), cols=4)
        g.move(1, 0); self.assertEqual(g.index, 1)
        g.move(-1, 0); self.assertEqual(g.index, 0)
        g.move(-1, 0); self.assertEqual(g.index, 3)  # wraps within row
        m = MenuList(["a", "b", "c"], window=2)
        m.move(-1); self.assertEqual(m.current, "c")
        vis, start = m.visible()
        self.assertEqual(len(vis), 2); self.assertIn("c", vis)

    def test_display_name_fallback(self):
        self.assertEqual(player_display_name("JOE", "star"), "JOE")
        self.assertEqual(player_display_name("", "star"), "STAR")


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ScoreStore(Path(self.tmp.name) / "local.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_unsynced_then_synced(self):
        sid = self.store.add_score({"game": "Pac-Man", "system": "arcade",
                                    "initials": "joe", "score": 5000})
        self.assertEqual(self.store.counts(), {"total": 1, "unsynced": 1})
        self.assertEqual(self.store.unsynced()[0]["initials"], "JOE")
        self.store.mark_synced([sid])
        self.assertEqual(self.store.counts()["unsynced"], 0)

    def test_top_scores_order(self):
        self.store.add_score({"game": "G", "score": 100})
        self.store.add_score({"game": "G", "score": 9999})
        self.store.add_score({"game": "Other", "score": 5})
        top = self.store.top_scores("G")
        self.assertEqual([r["score"] for r in top], [9999, 100])
        self.assertEqual(len(self.store.games()), 2)

    def test_pending_dedupe_and_resolve(self):
        payload = {"game": "G", "score": 42, "source_file": "/tmp/x.srm",
                   "fingerprint_suffix": "123:9"}
        self.assertTrue(self.store.add_pending(payload))
        self.assertFalse(self.store.add_pending(payload))
        self.assertEqual(self.store.pending_count(), 1)
        pid = self.store.pending_list()[0]["id"]
        self.store.resolve_pending(pid, "consumed")
        self.assertEqual(self.store.pending_count(), 0)

    def test_scan_rom_games(self):
        roms = Path(self.tmp.name) / "roms"; roms.mkdir()
        (roms / "super_mario_world (usa).sfc").write_bytes(b"x")
        (roms / "notes.txt").write_text("hi")
        (roms / "disc_game").mkdir()  # per-game folder (disc-based system)
        games = scan_rom_games({"snes": str(roms), "missing": str(roms / "nope")})
        self.assertEqual(len(games), 2)
        self.assertTrue(all(g["system"] == "snes" for g in games))
        self.assertTrue(any("Mario" in g["game"] for g in games))

    def test_gamelist_display_names(self):
        roms = Path(self.tmp.name) / "arcade"; roms.mkdir()
        (roms / "pacman.zip").write_bytes(b"x")
        (roms / "galaga.zip").write_bytes(b"x")
        (roms / "gamelist.xml").write_text(
            "<gameList><game><path>./pacman.zip</path><name>Pac-Man DX</name></game></gameList>",
            encoding="utf-8")
        games = scan_rom_games({"arcade": str(roms)})
        names = {g["game"] for g in games}
        self.assertIn("Pac-Man DX", names)      # from gamelist.xml, not filename
        self.assertIn("Galaga", names)          # prettified fallback

    def test_last_players_and_asc_order(self):
        self.store.add_score({"game": "Race", "score": 9000, "score_order": "asc",
                              "initials": "ACE", "character": "star",
                              "played_at": "2026-01-01T00:00:00Z"})
        self.store.add_score({"game": "Race", "score": 8500, "score_order": "asc",
                              "initials": "BOB", "character": "heart",
                              "played_at": "2026-01-02T00:00:00Z"})
        self.store.add_score({"game": "Race", "score": 99999, "initials": "ACE",
                              "character": "star", "played_at": "2026-01-03T00:00:00Z"})
        # NOTE third row defaults desc but game direction is set by first row (asc)
        top = self.store.top_scores("Race")
        self.assertEqual([r["score"] for r in top], [8500, 9000, 99999])
        players = self.store.last_players()
        self.assertEqual(players[0]["initials"], "ACE")   # most recent identity
        self.assertEqual(players[0]["plays"], 2)
        self.assertEqual(self.store.get_meta("last_identity"), "ACE|star")

    def test_migration_from_old_schema(self):
        import sqlite3
        db = Path(self.tmp.name) / "old.db"
        conn = sqlite3.connect(str(db))
        conn.executescript("""
            CREATE TABLE scores (
                id TEXT PRIMARY KEY, initials TEXT NOT NULL DEFAULT '',
                character TEXT NOT NULL DEFAULT '', game TEXT NOT NULL,
                system TEXT NOT NULL DEFAULT '', emulator TEXT NOT NULL DEFAULT '',
                score INTEGER NOT NULL, score_raw TEXT,
                source TEXT NOT NULL DEFAULT 'manual',
                cabinet_id TEXT NOT NULL DEFAULT '', played_at TEXT,
                synced INTEGER NOT NULL DEFAULT 0, server_seq INTEGER
            );
            INSERT INTO scores(id, game, score) VALUES('old1', 'Old Game', 100);
        """)
        conn.commit(); conn.close()
        store = ScoreStore(db)  # should add score_order without losing the row
        self.assertEqual(store.top_scores("Old Game")[0]["score"], 100)
        self.assertEqual(store.top_scores("Old Game")[0]["score_order"], "desc")
        store.add_score({"game": "Old Game", "score": 50, "score_order": "asc"})
        self.assertEqual(store.get_meta("last_identity"), None)

    def test_prettify(self):
        self.assertEqual(prettify_game_name("street_fighter-2.zip"), "Street Fighter 2")


class TestAutoImport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.store = ScoreStore(self.dir / "local.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_encoded_u32(self):
        data = bytearray(64)
        data[8:12] = (123456).to_bytes(4, "little")
        f = self.dir / "game.srm"; f.write_bytes(bytes(data))
        cfg = {"importers": [{"type": "encoded", "encoding": "u32le", "offset": 8,
                              "game": "Game", "system": "snes", "file": str(f)}]}
        self.assertEqual(auto_import.scan_importers(cfg, self.store), 1)
        self.assertEqual(self.store.pending_list()[0]["score"], 123456)
        self.assertEqual(auto_import.scan_importers(cfg, self.store), 0)  # deduped

    def test_bcd_and_range(self):
        data = bytearray(0x50)
        data[0x40:0x43] = bytes([0x01, 0x23, 0x40])
        f = self.dir / "nvram.dat"; f.write_bytes(bytes(data))
        self.assertEqual(bcd_parse_file(str(f)), 12340)
        cfg = {"importers": [{"type": "python", "module": "parsers.example_bcd",
                              "function": "parse_file", "game": "BCDGame",
                              "file": str(f), "max_score": 999}]}
        self.assertEqual(auto_import.scan_importers(cfg, self.store), 0)  # over max: ignored

    def test_regex(self):
        f = self.dir / "hiscores.txt"; f.write_text("SCORE 777\nOTHER 1\n")
        cfg = {"importers": [{"type": "regex", "pattern": r"(?m)^SCORE\s+(\d+)",
                              "game": "TextGame", "file": str(f)}]}
        self.assertEqual(auto_import.scan_importers(cfg, self.store), 1)
        self.assertEqual(self.store.pending_list()[0]["score"], 777)


class TestServerAndSync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port = free_port()
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.db = str(Path(cls.tmp.name) / "server.db")
        cls.token = "test-token-123"
        cls.proc = subprocess.Popen(
            [sys.executable, str(ROOT / "server" / "score_server.py"),
             "--host", "127.0.0.1", "--port", str(cls.port), "--db", cls.db,
             "--cabinet-token", cls.token],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(cls.base + "/api/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                if cls.proc.poll() is not None:
                    out = cls.proc.stdout.read() if cls.proc.stdout else ""
                    raise RuntimeError(f"server died: {out}")
                time.sleep(0.2)
        else:
            raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()
        cls.tmp.cleanup()

    def req(self, method, path, body=None, token=None):
        data = None if body is None else json.dumps(body).encode()
        r = urllib.request.Request(self.base + path, data=data, method=method)
        r.add_header("Content-Type", "application/json")
        if token: r.add_header("X-API-Token", token)
        try:
            with urllib.request.urlopen(r, timeout=5) as resp:
                raw = resp.read().decode()
                return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            return e.code, json.loads(raw) if raw else {}

    def test_01_auth_required_for_write(self):
        status, _ = self.req("POST", "/api/scores", {"game": "G", "score": 1})
        self.assertEqual(status, 401)

    def test_02_post_and_idempotent_duplicate(self):
        payload = {"id": "test-score-001", "game": "Test Game", "system": "arcade",
                   "initials": "ACE", "character": "star", "score": 424242,
                   "source": "manual", "cabinet_id": "cabinet-test"}
        s1, r1 = self.req("POST", "/api/scores", payload, self.token)
        self.assertEqual(s1, 201); self.assertIn("test-score-001", r1["accepted"])
        s2, r2 = self.req("POST", "/api/scores", payload, self.token)
        self.assertIn("test-score-001", r2["duplicates"])
        _, health = self.req("GET", "/api/health")
        self.assertEqual(health["scores"], 1)

    def test_03_validation_rejects_bad(self):
        s, r = self.req("POST", "/api/scores/bulk",
                        {"scores": [{"score": 5}]}, self.token)  # no game
        self.assertEqual(len(r["rejected"]), 1)

    def test_04_leaderboard_order_and_games(self):
        self.req("POST", "/api/scores",
                 {"game": "Test Game", "system": "arcade", "score": 10,
                  "initials": "BOB"}, self.token)
        _, rows = self.req("GET", "/api/leaderboard?game=Test%20Game")
        self.assertEqual([r["score"] for r in rows], [424242, 10])
        _, games = self.req("GET", "/api/games")
        self.assertEqual(games[0]["game"], "Test Game")
        _, players = self.req("GET", "/api/players?q=ACE")
        self.assertEqual(players[0]["plays"], 1)

    def test_05_pull_with_token(self):
        s, data = self.req("GET", "/api/pull?since=0", token=self.token)
        self.assertEqual(s, 200)
        self.assertGreaterEqual(len(data["rows"]), 2)
        s2, _ = self.req("GET", "/api/pull?since=0")
        self.assertEqual(s2, 401)

    def test_06_web_page_served(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as r:
            body = r.read().decode()
        self.assertIn("SCOREBOARD", body)
        with urllib.request.urlopen(self.base + "/app.js", timeout=5) as r:
            self.assertIn("leaderboard", r.read().decode())

    def test_07_cabinet_sync_roundtrip(self):
        sys.path.insert(0, str(ROOT / "cabinet"))
        from sync_client import SyncClient
        with tempfile.TemporaryDirectory() as td:
            cab = ScoreStore(Path(td) / "cab.db")
            cab.add_score({"game": "Sync Game", "score": 777, "initials": "SYN",
                           "cabinet_id": "cabinet-test"})
            client = SyncClient(cab, self.base, self.token)
            result = client.sync_once()
            self.assertTrue(result["online"], result)
            self.assertEqual(result["pushed"], 1)
            self.assertEqual(cab.counts()["unsynced"], 0)
            # a second cabinet store pulls it down
            cab2 = ScoreStore(Path(td) / "cab2.db")
            client2 = SyncClient(cab2, self.base, self.token)
            result2 = client2.sync_once()
            self.assertGreaterEqual(result2["pulled"], 1)
            names = [g["game"] for g in cab2.games()]
            self.assertIn("Sync Game", names)

    def test_08_asc_leaderboard_health_and_games(self):
        for sc in (9000, 8500):
            self.req("POST", "/api/scores",
                     {"game": "Race Game", "system": "arcade", "score": sc,
                      "score_order": "asc", "initials": "SPE"}, self.token)
        _, rows = self.req("GET", "/api/leaderboard?game=Race%20Game")
        self.assertEqual([r["score"] for r in rows], [8500, 9000])  # low wins
        self.assertEqual(rows[0]["score_order"], "asc")
        _, games = self.req("GET", "/api/games")
        race = next(g for g in games if g["game"] == "Race Game")
        self.assertEqual(race["top_score"], 8500)
        self.assertEqual(race["score_order"], "asc")
        _, health = self.req("GET", "/api/health")
        self.assertGreaterEqual(health["players"], 1)
        self.assertGreaterEqual(health["games"], 3)

    def test_09_sse_ready_event(self):
        with urllib.request.urlopen(self.base + "/api/events", timeout=5) as r:
            first = r.readline().decode("utf-8", "ignore").strip()
        self.assertTrue(first.startswith("event: ready"), first)

    def test_10_delete_score(self):
        _, before = self.req("GET", "/api/health")
        s, r = self.req("DELETE", "/api/scores/test-score-001", token=self.token)
        self.assertEqual(s, 200); self.assertEqual(r.get("deleted"), "test-score-001")
        _, after = self.req("GET", "/api/health")
        self.assertEqual(after["scores"], before["scores"] - 1)
        s2, _ = self.req("DELETE", "/api/scores/test-score-001", token=self.token)
        self.assertEqual(s2, 404)


class TestEsdeMergeAndTone(unittest.TestCase):
    def test_merge_create_existing_and_idempotent(self):
        import xml.etree.ElementTree as ET
        import esde_merge
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "es_systems.xml"
            msg = esde_merge.merge(target)  # create
            self.assertIn("Created", msg)
            root = ET.parse(str(target)).getroot()
            self.assertEqual(len(root.findall("system")), 1)
            # add another system by hand, merge again -> inserts scoreboard? already there: idempotent
            text = target.read_text(encoding="utf-8")
            text = text.replace("</systemList>",
                                "<system><name>other</name></system></systemList>")
            target.write_text(text, encoding="utf-8")
            msg2 = esde_merge.merge(target)
            self.assertIn("already present", msg2)
            self.assertEqual(len(ET.parse(str(target)).getroot().findall("system")), 2)
            # fresh existing file without scoreboard -> insert + backup
            target2 = Path(td) / "other.xml"
            target2.write_text("<systemList><system><name>snes</name></system></systemList>",
                               encoding="utf-8")
            esde_merge.merge(target2)
            names = [s.findtext("name") for s in ET.parse(str(target2)).getroot().findall("system")]
            self.assertEqual(sorted(names), ["scoreboard", "snes"])
            backups = list(Path(td).glob("other.xml.bak-*"))
            self.assertEqual(len(backups), 1)
            # malformed target
            bad = Path(td) / "bad.xml"; bad.write_text("<oops/>", encoding="utf-8")
            with self.assertRaises(ValueError):
                esde_merge.merge(bad)

    def test_tone_wav(self):
        import io, wave
        import arcade_ui
        data = arcade_ui.make_tone_wav(880, 0.1)
        with wave.open(io.BytesIO(data), "rb") as wav:
            self.assertEqual(wav.getframerate(), 22050)
            self.assertEqual(wav.getnchannels(), 1)
            self.assertGreater(wav.getnframes(), 2000)
            self.assertLess(wav.getnframes(), 2400)


class TestCabinetUiHeadless(unittest.TestCase):
    """Drive the real pygame UI (dummy video driver) through full flows.
    Skipped automatically where pygame is not installed (server-only setups)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        if importlib.util.find_spec("pygame") is None:
            raise unittest.SkipTest("pygame not installed")
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    def test_manual_and_pending_flows_render_and_save(self):
        import pygame
        sys.path.insert(0, str(ROOT / "cabinet"))
        import arcade_ui
        pygame.init()
        try:
            with tempfile.TemporaryDirectory() as td:
                store = ScoreStore(Path(td) / "ui.db")
                store.add_score({"game": "Pac-Man", "system": "arcade",
                                 "initials": "ACE", "character": "star", "score": 100})
                cfg = {"board_limit": 3, "background_sync": False,
                       "display": {"width": 800, "height": 450, "fullscreen": False},
                       "input": {}, "rom_dirs": {}, "cabinet_id": "test-cab"}
                app = arcade_ui.CabinetApp(pygame, cfg, store, fullscreen=False)
                try:
                    app.draw()  # board
                    app.handle({"confirm"})
                    self.assertEqual(app.state, "game"); app.draw()
                    app.handle({"confirm"})
                    self.assertEqual(app.state, "player"); app.draw()
                    app.handle({"confirm"})  # "New player" (first item)
                    self.assertEqual(app.state, "char"); app.draw()
                    app.handle({"right", "down"})  # move in grid
                    app.handle({"confirm"})
                    self.assertEqual(app.state, "initials"); app.draw()
                    app.handle({"up"})       # A -> B
                    app.handle({"confirm"})  # next slot
                    app.handle({"up"})       # A -> B
                    app.handle({"start"})    # done -> score
                    self.assertEqual(app.state, "score"); app.draw()
                    app.handle({"up"}); app.handle({"up"}); app.handle({"up"})  # 3
                    app.handle({"confirm"})  # 30
                    app.handle({"up"}); app.handle({"up"})  # 32
                    app.handle({"confirm"})  # 320
                    app.handle({"up"})       # 321
                    app.handle({"start"})
                    self.assertEqual(app.state, "summary"); app.draw()
                    app.handle({"confirm"})  # save
                    self.assertEqual(app.state, "board")
                    top = store.top_scores("Pac-Man")[0]
                    self.assertEqual(top["score"], 321)
                    self.assertEqual(top["initials"], "BBA")
                    self.assertEqual(top["character"], "circle")  # right+down from star (index 5)
                    app.draw()

                    # detected-score (auto-import) claim flow
                    store.add_pending({"game": "Pac-Man", "system": "arcade", "score": 9000,
                                       "source_file": "/tmp/pac.srm",
                                       "fingerprint_suffix": "1:2"})
                    app.handle({"alt"})
                    self.assertEqual(app.state, "pending_list"); app.draw()
                    app.handle({"confirm"})
                    self.assertEqual(app.state, "player")
                    app.handle({"confirm"})  # new player
                    self.assertEqual(app.state, "char")
                    app.handle({"confirm"})  # character
                    app.handle({"start"})    # skip initials -> summary (prefilled)
                    self.assertEqual(app.state, "summary"); app.draw()
                    app.handle({"confirm"})
                    self.assertEqual(app.state, "board")
                    self.assertEqual(store.top_scores("Pac-Man")[0]["score"], 9000)
                    self.assertEqual(store.pending_count(), 0)

                    # recent-player shortcut: pick AAA/star, skip char+initials
                    app.handle({"confirm"})  # board -> game
                    app.handle({"confirm"})  # game -> player
                    self.assertEqual(app.state, "player")
                    idx = next(i for i, it in enumerate(app.player_menu.items)
                               if it.get("kind") == "recent" and it.get("initials") == "AAA")
                    app.player_menu.index = idx
                    app.handle({"confirm"})
                    self.assertEqual(app.state, "score")  # jumped straight there
                    self.assertEqual(app.initials_ed.text(), "AAA")
                    app.draw()
                    app.handle({"up"})       # score 1
                    app.handle({"start"})    # summary
                    app.handle({"confirm"})  # save
                    latest = store.recent(limit=1)[0]
                    self.assertEqual(latest["initials"], "AAA")
                    self.assertEqual(latest["character"], "star")
                    self.assertEqual(latest["score"], 1)
                    # render every remaining screen for good measure
                    for st in ("game", "player", "char", "initials", "score", "pending_list"):
                        app.state = st; app.draw()
                finally:
                    app.close()
        finally:
            pygame.quit()


if __name__ == "__main__":
    unittest.main()
