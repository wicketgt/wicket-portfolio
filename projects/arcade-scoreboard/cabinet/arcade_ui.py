#!/usr/bin/env python3
"""
Fullscreen cabinet leaderboard + score entry. Joystick only - no keyboard.

Launched from ES-DE as a "system" (see README / install-cabinet.sh).
Controls (defaults, remap in config.json "input"):
    D-pad / left stick / WASD-arrows ... navigate & cycle letters/digits
    Button 0 (CONFIRM) ................. select / next / add digit
    Button 1 (BACK) .................... back / delete digit (x2 on board = exit)
    Button 2 (ALT) ..................... detected-score menu / discard
    Button 9 (START) ................... skip step / finish / sync now

Player identity without typing: pick a character icon (★♥♞…) and,
optionally, 3 initials cycled with up/down. Both are stored; the icon
alone is a fine identity. Game is picked from the actual ROM list /
games already on the board, so no text entry is ever needed.

Dev use:  python3 arcade_ui.py --windowed     (arrows + Enter/Esc work)
Mapping help (cabinet back home):  python3 arcade_ui.py --calibrate
"""
from __future__ import annotations

import argparse
import io
import math
import os
import struct
import sys
import wave
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from score_store import ScoreStore, now_iso, scan_rom_games  # noqa: E402
from sync_client import SyncClient, load_config  # noqa: E402
from ui_logic import (  # noqa: E402
    CHARACTERS, GLYPH_BY_ID, GridPicker, InitialsEditor, MenuList,
    ScoreEditor, format_score, player_display_name,
)

BG = (8, 10, 22)
PANEL = (18, 22, 42)
PANEL2 = (26, 32, 60)
LINE = (58, 70, 122)
TEXT = (238, 241, 255)
DIM = (154, 165, 199)
YELLOW = (255, 207, 63)
CYAN = (55, 224, 255)
PINK = (255, 92, 168)
GREEN = (93, 255, 143)
RED = (255, 92, 92)


def resolve_db(cfg, config_path):
    db = Path(cfg.get("database", "scores_local.db")).expanduser()
    if db.is_absolute():
        return db
    base = Path(config_path).expanduser().parent if config_path else HERE
    return base / db


FONT_PATHS = [
    "/usr/share/fonts/TTF/DejaVuSans{bold}.ttf",                      # Arch
    "/usr/share/fonts/truetype/dejavu/DejaVuSans{bold}.ttf",          # Debian / Pi
    "/usr/share/fonts/dejavu/DejaVuSans{bold}.ttf",
]
FONT_NAMES = ["DejaVu Sans", "dejavusans", "Liberation Sans", "Noto Sans", "Arial"]


def make_font(pg, size, bold=False):
    """Prefer DejaVu: it covers the character glyphs (star, knight, crown…)."""
    suffix = "-Bold" if bold else ""
    for template in FONT_PATHS:
        path = template.format(bold=suffix)
        if os.path.exists(path):
            try:
                return pg.font.Font(path, size)
            except Exception:
                pass
    for name in FONT_NAMES:
        try:
            if pg.font.match_font(name):
                return pg.font.SysFont(name, size, bold=bold)
        except Exception:
            pass
    return pg.font.SysFont("dejavusans", size, bold=bold)


def make_tone_wav(freq, duration=0.08, volume=0.22, sample_rate=22050):
    """One soft sine blip as WAV bytes (no audio assets needed)."""
    frames = int(sample_rate * duration)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(sample_rate)
        samples = []
        for i in range(frames):
            envelope = 1.0 - (i / max(1, frames)) * 0.7  # gentle decay, no click
            value = int(volume * envelope * 32767 * math.sin(2 * math.pi * freq * i / sample_rate))
            samples.append(struct.pack("<h", value))
        wav.writeframes(b"".join(samples))
    return buf.getvalue()


def fit_text(font, text, max_width):
    text = str(text)
    if font.size(text)[0] <= max_width:
        return text
    while text and font.size(text + "…")[0] > max_width:
        text = text[:-1]
    return text + "…"


class CabinetApp:
    def __init__(self, pg, config, store, fullscreen=True):
        self.pg = pg
        self.cfg = config
        self.store = store
        self.in_cfg = config.get("input", {}) or {}
        disp = config.get("display", {}) or {}
        w = int(disp.get("width", 1280)); h = int(disp.get("height", 720))
        flags = pg.FULLSCREEN if (fullscreen and disp.get("fullscreen", True)) else 0
        self.screen = pg.display.set_mode((w, h), flags)
        pg.display.set_caption("Arcade Scoreboard")
        self.w, self.h = self.screen.get_size()
        u = min(self.w, self.h) / 720.0
        def F(size, bold=False):
            return make_font(pg, max(12, int(size * u)), bold=bold)
        self.f_title = F(52, True); self.f_h = F(34, True); self.f_big = F(64, True)
        self.f_norm = F(28); self.f_small = F(21); self.f_tiny = F(17)
        self.clock = pg.time.Clock()
        self.sound_enabled = bool(config.get("sound", True))
        self._tones = {}
        self._init_sound()
        self.joysticks = []
        try:
            pg.joystick.init()
            for i in range(pg.joystick.get_count()):
                joy = pg.joystick.Joystick(i); joy.init(); self.joysticks.append(joy)
        except Exception as exc:
            print(f"joystick init failed: {exc}", flush=True)
        self.running = True
        self.state = "board"
        self.last_action = time.time()
        self.last_cycle = time.time()
        self.last_any = time.time()
        self.exit_armed_until = 0.0
        self.toast = ""; self.toast_until = 0.0
        self.board_game_idx = 0
        self.board_offset = 0
        self.dir_next = {}          # direction -> next repeat time
        self.dir_held = set()
        # add-score flow state
        self.flow = "manual"        # or "pending"
        self.pending_id = None
        self.pending_score = None
        self.sel_game = {"game": "", "system": "", "emulator": ""}
        self.char_id_selected = True
        self.char_picker = GridPicker(len(CHARACTERS), cols=4)
        self.initials_ed = InitialsEditor(int(config.get("initials_slots", 3)))
        self.score_ed = ScoreEditor()
        self.game_menu = MenuList([], window=9)
        self.pending_menu = MenuList([], window=9)
        self.player_menu = MenuList([], window=9)
        self.flow_entry = "new"  # new | recent | skip (how identity was chosen)
        # sync worker
        self.sync_stop = threading.Event()
        self.sync_wake = threading.Event()
        self.sync_status = {"online": False, "error": "", "unsynced": 0, "at": 0.0}
        self.sync_thread = None
        if config.get("background_sync", True):
            self.sync_thread = threading.Thread(target=self._sync_worker, daemon=True)
            self.sync_thread.start()

    # -- background sync -------------------------------------------------
    def _sync_worker(self):
        client = SyncClient(self.store, self.cfg.get("server_url", "http://127.0.0.1:8765"),
                            self.cfg.get("api_token", ""))
        try:
            import auto_import
        except Exception:
            auto_import = None
        interval = max(3, int(self.cfg.get("sync_interval_seconds", 15)))
        import_every = max(5, int(self.cfg.get("import_scan_seconds", 30)))
        last_import = 0.0
        while not self.sync_stop.is_set():
            if auto_import is not None and time.time() - last_import >= import_every:
                last_import = time.time()
                try:
                    auto_import.scan_importers(self.cfg, self.store)
                except Exception as exc:
                    self.sync_status["error"] = f"import: {exc}"
            result = client.sync_once()
            self.sync_status.update(online=result["online"], error=result.get("error", ""),
                                    at=time.time(), unsynced=self.store.counts()["unsynced"])
            self.sync_wake.wait(timeout=interval)
            self.sync_wake.clear()

    def close(self):
        self.sync_stop.set()
        self.sync_wake.set()

    # -- sound (generated blips, no assets; silently off if unavailable) -----
    def _init_sound(self):
        if not self.sound_enabled:
            return
        try:
            if not self.pg.mixer.get_init():
                self.pg.mixer.init(frequency=22050, size=-16, channels=2)
            self.sound_enabled = True
        except Exception:
            self.sound_enabled = False

    def play_tone(self, freq, duration=0.08):
        if not self.sound_enabled:
            return
        try:
            key = (freq, duration)
            if key not in self._tones:
                self._tones[key] = self.pg.mixer.Sound(buffer=make_tone_wav(freq, duration))
            self._tones[key].play()
        except Exception:
            self.sound_enabled = False

    # -- input ------------------------------------------------------------
    def poll_actions(self):
        pg = self.pg
        actions = set()
        # discrete buttons (keyboard + joystick)
        confirm_b = int(self.in_cfg.get("confirm_button", 0))
        back_b = int(self.in_cfg.get("back_button", 1))
        alt_b = int(self.in_cfg.get("alt_button", 2))
        start_b = int(self.in_cfg.get("start_button", 9))
        for ev in pg.event.get():
            if ev.type == pg.QUIT:
                self.running = False
            elif ev.type == pg.KEYDOWN:
                if not self.in_cfg.get("keyboard", True):
                    continue
                if ev.key in (pg.K_RETURN, pg.K_KP_ENTER):
                    actions.add("confirm")
                elif ev.key in (pg.K_ESCAPE, pg.K_BACKSPACE):
                    actions.add("back")
                elif ev.key in (pg.K_TAB, pg.K_x, pg.K_X):
                    actions.add("alt")
                elif ev.key == pg.K_SPACE:
                    actions.add("start")
            elif ev.type == pg.JOYBUTTONDOWN:
                if ev.button == confirm_b: actions.add("confirm")
                elif ev.button == back_b: actions.add("back")
                elif ev.button == alt_b: actions.add("alt")
                elif ev.button == start_b: actions.add("start")
        # held directions with repeat (d-pad buttons, hat, axes, keys)
        held = set()
        if self.in_cfg.get("keyboard", True):
            keys = pg.key.get_pressed()
            if keys[pg.K_UP] or keys[pg.K_w]: held.add("up")
            if keys[pg.K_DOWN] or keys[pg.K_s]: held.add("down")
            if keys[pg.K_LEFT] or keys[pg.K_a]: held.add("left")
            if keys[pg.K_RIGHT] or keys[pg.K_d]: held.add("right")
        dpad = self.in_cfg.get("dpad_buttons", {}) or {}
        for joy in self.joysticks:
            try:
                for name, btn in (("up", dpad.get("up")), ("down", dpad.get("down")),
                                  ("left", dpad.get("left")), ("right", dpad.get("right"))):
                    if btn is not None and joy.get_button(int(btn)):
                        held.add(name)
                hat_x, hat_y = joy.get_hat(0)
                if hat_y > 0: held.add("up")
                if hat_y < 0: held.add("down")
                if hat_x < 0: held.add("left")
                if hat_x > 0: held.add("right")
                if joy.get_numaxes() > 0 and abs(joy.get_axis(0)) > 0.55:
                    held.add("right" if joy.get_axis(0) > 0 else "left")
                if joy.get_numaxes() > 1 and abs(joy.get_axis(1)) > 0.55:
                    held.add("down" if joy.get_axis(1) > 0 else "up")
            except Exception:
                pass
        now = time.time()
        for d in ("up", "down", "left", "right"):
            if d in held:
                if d not in self.dir_held or now >= self.dir_next.get(d, 0):
                    actions.add(d)
                    delay = 0.38 if d not in self.dir_held else 0.14
                    self.dir_next[d] = now + delay
            else:
                self.dir_next.pop(d, None)
        self.dir_held = held
        if actions:
            self.last_action = now
            self.last_any = now
        return actions

    # -- helpers -----------------------------------------------------------
    def toast_msg(self, text, seconds=3.0):
        self.toast = text
        self.toast_until = time.time() + seconds

    def available_games(self):
        items, seen = [], set()
        for g in self.store.games():
            key = (g["game"].lower(), g["system"].lower())
            seen.add(key)
            items.append({"game": g["game"], "system": g.get("system", ""), "emulator": ""})
        for g in scan_rom_games(self.cfg.get("rom_dirs", {}) or {}):
            key = (g["game"].lower(), g["system"].lower())
            if key not in seen:
                seen.add(key); items.append(g)
        return items

    def player_items(self):
        """Who's playing? New player, recent identities (quick re-use), or skip."""
        items = [{"kind": "new", "label": "New player", "sub": "character + initials"}]
        for p in self.store.last_players(limit=6):
            glyph = GLYPH_BY_ID.get(p.get("character", ""), "")
            label = (glyph + " " if glyph else "") + player_display_name(p.get("initials", ""), p.get("character", ""))
            items.append({"kind": "recent", "label": label, "sub": "recent player",
                          "initials": p.get("initials", ""), "character": p.get("character", "")})
        items.append({"kind": "skip", "label": "Just the score", "sub": "no name"})
        return items

    def _enter_player(self):
        self.player_menu.set_items(self.player_items())
        self.state = "player"

    def _apply_player(self, item):
        kind = item.get("kind", "new")
        self.flow_entry = kind
        slots = int(self.cfg.get("initials_slots", 3))
        if kind == "recent":
            char_id = item.get("character", "")
            self.char_id_selected = bool(char_id)
            if char_id in GLYPH_BY_ID:
                idx = next(i for i, (cid, _, _) in enumerate(CHARACTERS) if cid == char_id)
                self.char_picker.select(idx)
            self.initials_ed = InitialsEditor(slots, initial=item.get("initials", ""))
            if not item.get("initials"):
                self.initials_ed.clear()
        elif kind == "skip":
            self.char_id_selected = False
            self.initials_ed = InitialsEditor(slots)
            self.initials_ed.clear()
        else:  # new
            self.char_id_selected = True
            self.initials_ed = InitialsEditor(slots)
        # recent/skip jump straight past character+initials entry
        self.state = "summary" if self.flow == "pending" else "score"

    def start_add_flow(self, flow="manual", pending=None):
        self.char_id_selected = True
        self.flow_entry = "new"
        self.flow = flow
        self.pending_id = pending["id"] if pending else None
        self.pending_score = pending["score"] if pending else None
        self.char_picker = GridPicker(len(CHARACTERS), cols=4)
        self.initials_ed = InitialsEditor(int(self.cfg.get("initials_slots", 3)))
        self.score_ed = ScoreEditor(initial=pending["score"] if pending else None)
        if pending:
            self.sel_game = {"game": pending["game"], "system": pending.get("system", ""),
                             "emulator": pending.get("emulator", "")}
            self._enter_player()
        else:
            self.game_menu.set_items(self.available_games())
            # preselect the game currently on the board
            games = self.store.games()
            if games and self.board_game_idx < len(games):
                cur = games[self.board_game_idx]
                for i, g in enumerate(self.game_menu.items):
                    if g["game"] == cur["game"] and g["system"] == cur.get("system", ""):
                        self.game_menu.index = i; break
            self.state = "game"

    def after_initials(self):
        if self.flow == "pending" and self.pending_score is not None:
            self.state = "summary"
        else:
            self.state = "score"

    def save_score(self):
        char_id = CHARACTERS[self.char_picker.index][0] if self.char_id_selected else ""
        pend = None
        if self.flow == "pending":
            pend = next((p for p in self.store.pending_list() if p["id"] == self.pending_id), None)
        if pend:
            score_order = pend.get("score_order", "desc")
        else:
            lower = {str(g).lower() for g in self.cfg.get("lower_is_better_games", []) or []}
            score_order = "asc" if self.sel_game["game"].lower() in lower else "desc"
        payload = {
            "initials": self.initials_ed.text(),
            "character": char_id,
            "game": self.sel_game["game"],
            "system": self.sel_game.get("system", ""),
            "emulator": self.sel_game.get("emulator", ""),
            "score": self.pending_score if self.flow == "pending" else self.score_ed.value(),
            "source": (pend or {}).get("source", "manual") if pend else "manual",
            "cabinet_id": self.cfg.get("cabinet_id", "cabinet-01"),
            "played_at": now_iso(),
            "score_order": score_order,
        }
        if pend:
            payload["score_raw"] = str(payload["score"])
        try:
            self.store.add_score(payload)
        except Exception as exc:
            self.toast_msg(f"Save failed: {exc}", 5)
            return
        if self.pending_id:
            self.store.resolve_pending(self.pending_id, "consumed")
        self.toast_msg("★ Score saved! ★")
        self.play_tone(988, 0.16)
        self.pending_id = None; self.pending_score = None; self.flow = "manual"; self.flow_entry = "new"
        for i, g in enumerate(self.store.games()):
            if g["game"] == payload["game"] and g.get("system", "") == payload["system"]:
                self.board_game_idx = i; self.board_offset = 0; break
        self.state = "board"
        self.sync_wake.set()  # push it to the home server right away if reachable

    # -- state machine ------------------------------------------------------
    def handle(self, actions):
        st = self.state
        if st == "board":
            self._handle_board(actions)
        elif st == "game":
            if "up" in actions: self.game_menu.move(-1)
            if "down" in actions: self.game_menu.move(1)
            if "confirm" in actions and self.game_menu.current:
                self.sel_game = dict(self.game_menu.current)
                self.char_id_selected = True
                self._enter_player()
            elif "back" in actions or "start" in actions:
                self.state = "board"
        elif st == "player":
            if "up" in actions: self.player_menu.move(-1)
            if "down" in actions: self.player_menu.move(1)
            if "confirm" in actions and self.player_menu.current:
                item = self.player_menu.current
                if item.get("kind") == "new":
                    self.flow_entry = "new"
                    self.char_id_selected = True
                    self.state = "char"
                else:
                    self._apply_player(item)
            elif "start" in actions:
                self._apply_player({"kind": "skip"})
            elif "back" in actions:
                self.state = "board" if self.flow == "pending" else "game"
                if self.flow == "pending":
                    self.pending_id = None; self.pending_score = None; self.flow = "manual"
        elif st == "char":
            dx = ("right" in actions) - ("left" in actions)
            dy = ("down" in actions) - ("up" in actions)
            if dx or dy: self.char_picker.move(dx, dy)
            if "confirm" in actions:
                self.char_id_selected = True
                self.state = "initials"
            elif "start" in actions:
                self.char_id_selected = False
                self.state = "initials"
            elif "back" in actions:
                self.state = "player"
        elif st == "initials":
            if "up" in actions: self.initials_ed.cycle(1)
            if "down" in actions: self.initials_ed.cycle(-1)
            if "left" in actions: self.initials_ed.move(-1)
            if "right" in actions: self.initials_ed.move(1)
            if "confirm" in actions:
                if not self.initials_ed.advance():
                    self.after_initials()
            elif "start" in actions:
                self.after_initials()
            elif "back" in actions:
                self.state = "char"
        elif st == "score":
            if "up" in actions: self.score_ed.cycle(1)
            if "down" in actions: self.score_ed.cycle(-1)
            if "left" in actions: self.score_ed.backspace()
            if "right" in actions: self.score_ed.append_digit()
            if "confirm" in actions: self.score_ed.append_digit()
            elif "start" in actions: self.state = "summary"
            elif "back" in actions:
                if len(self.score_ed.digits) > 1:
                    self.score_ed.backspace()
                else:
                    self.state = "initials" if self.flow_entry == "new" else "player"
        elif st == "summary":
            if "confirm" in actions: self.save_score()
            elif "back" in actions:
                if self.flow_entry != "new":
                    self.state = "player"
                else:
                    self.state = "initials" if self.flow == "pending" else "score"
        elif st == "pending_list":
            if "up" in actions: self.pending_menu.move(-1)
            if "down" in actions: self.pending_menu.move(1)
            if "confirm" in actions and self.pending_menu.current:
                self.start_add_flow("pending", self.pending_menu.current)
            elif "alt" in actions and self.pending_menu.current:
                self.store.resolve_pending(self.pending_menu.current["id"], "discarded")
                self.toast_msg("Detected score discarded")
                self._enter_pending(back_if_empty=True)
            elif "back" in actions or "start" in actions:
                self.state = "board"

    def _handle_board(self, actions):
        games = self.store.games()
        limit = int(self.cfg.get("board_limit", 10))
        if "left" in actions and games:
            self.board_game_idx = (self.board_game_idx - 1) % len(games)
            self.board_offset = 0; self.last_cycle = time.time()
        if "right" in actions and games:
            self.board_game_idx = (self.board_game_idx + 1) % len(games)
            self.board_offset = 0; self.last_cycle = time.time()
        if "up" in actions:
            self.board_offset = max(0, self.board_offset - 1)
        if "down" in actions and games:
            total = len(self.store.top_scores(games[self.board_game_idx % len(games)]["game"],
                                              games[self.board_game_idx % len(games)].get("system", ""), limit=10000))
            self.board_offset = min(max(0, total - limit), self.board_offset + 1)
        if "confirm" in actions:
            self.char_id_selected = True
            self.start_add_flow("manual")
        elif "alt" in actions:
            if self.store.pending_count() > 0:
                self._enter_pending()
            else:
                self.toast_msg("No detected scores yet - finish a game first")
        elif "start" in actions:
            self.sync_wake.set()
            self.toast_msg("Syncing with home server…")
        elif "back" in actions:
            if time.time() < self.exit_armed_until:
                self.running = False
            else:
                self.exit_armed_until = time.time() + 3
                self.toast_msg("Press BACK again to exit to ES-DE")

    def _enter_pending(self, back_if_empty=False):
        items = self.store.pending_list()
        if not items:
            self.state = "board"
            if back_if_empty: self.toast_msg("No more detected scores")
            return
        self.pending_menu.set_items(items)
        self.state = "pending_list"

    # -- drawing --------------------------------------------------------------
    def text(self, txt, font, color=TEXT, cx=None, x=None, y=0, cy=None):
        surf = font.render(str(txt), True, color)
        rect = surf.get_rect()
        if cx is not None: rect.centerx = cx
        if x is not None: rect.x = x
        if cy is not None: rect.centery = cy
        else: rect.y = y
        self.screen.blit(surf, rect)
        return rect

    def footer(self, hint):
        pg = self.pg
        pg.draw.rect(self.screen, PANEL, (0, self.h - int(self.h * 0.075), self.w, int(self.h * 0.075)))
        pg.draw.line(self.screen, LINE, (0, self.h - int(self.h * 0.075)), (self.w, self.h - int(self.h * 0.075)), 2)
        self.text(fit_text(self.f_small, hint, self.w - 40), self.f_small, DIM, cx=self.w // 2,
                  y=self.h - int(self.h * 0.075) + int(self.h * 0.02))

    def draw_board(self):
        pg = self.pg
        self.screen.fill(BG)
        games = self.store.games()
        pending = self.store.pending_count()
        self.text("★ SCOREBOARD ★", self.f_title, YELLOW, cx=self.w // 2, y=int(self.h * 0.03))
        if games:
            g = games[self.board_game_idx % len(games)]
            name = fit_text(self.f_h, g["game"], self.w - 120)
            self.text(name, self.f_h, CYAN, cx=self.w // 2, y=int(self.h * 0.13))
            rows = self.store.top_scores(g["game"], g.get("system", ""), limit=10000)
            sub = g.get("system", "").upper()
            if rows and rows[0].get("score_order") == "asc":
                sub = (sub + " · " if sub else "") + "LOWER IS BETTER"
            if sub: self.text(sub, self.f_small, DIM, cx=self.w // 2, y=int(self.h * 0.20))
            limit = int(self.cfg.get("board_limit", 10))
            self.board_offset = max(0, min(self.board_offset, max(0, len(rows) - limit)))
            top_y = int(self.h * 0.26); row_h = int((self.h * 0.54) / max(1, limit))
            for i, r in enumerate(rows[self.board_offset:self.board_offset + limit]):
                rank = self.board_offset + i + 1
                y = top_y + i * row_h
                ty = y + max(0, (row_h - self.f_norm.size("0")[1]) // 2)  # vertically centred in row
                if rank == 1:
                    pg.draw.rect(self.screen, PANEL2, (int(self.w * 0.12), y - 2, int(self.w * 0.76), row_h - 2), border_radius=8)
                color = YELLOW if rank == 1 else TEXT
                self.text(f"{rank}.", self.f_norm, CYAN if rank > 1 else YELLOW, x=int(self.w * 0.16), y=ty)
                glyph = GLYPH_BY_ID.get(r.get("character", ""), "")
                who = (glyph + " " if glyph else "") + player_display_name(r.get("initials", ""), r.get("character", ""))
                last_id = self.store.get_meta("last_identity", "")
                if last_id and "|" in last_id and (r.get("initials") or r.get("character")) \
                        and f"{r.get('initials','')}|{r.get('character','')}" == last_id:
                    who += " <YOU>"
                self.text(fit_text(self.f_norm, who, int(self.w * 0.38)), self.f_norm, color, x=int(self.w * 0.26), y=ty)
                self.text(format_score(r["score"]), self.f_norm, color, x=int(self.w * 0.66), y=ty)
            if len(games) > 1:
                self.text(f"<  {self.board_game_idx % len(games) + 1} / {len(games)}  >", self.f_small, DIM,
                          cx=self.w // 2, y=int(self.h * 0.875))
        else:
            self.text("NO SCORES YET", self.f_h, CYAN, cx=self.w // 2, y=int(self.h * 0.35))
            self.text("Press CONFIRM and be the first on the board!", self.f_norm, DIM, cx=self.w // 2, y=int(self.h * 0.45))
        if pending:
            blink = int(time.time()) % 2 == 0
            msg = f"★ {pending} detected score(s) - press ALT to claim ★"
            self.text(msg, self.f_norm, YELLOW if blink else GREEN, cx=self.w // 2, y=int(self.h * 0.825))
        # sync status
        st = self.sync_status
        dot = GREEN if st["online"] else RED
        pg.draw.circle(self.screen, dot, (self.w - 42, self.h - 30), 10)
        unsynced = self.store.counts()["unsynced"]
        label = "SYNCED" if st["online"] else "OFFLINE"
        if unsynced: label += f" · {unsynced} to send"
        self.text(label, self.f_tiny, DIM, x=self.w - int(self.w * 0.20), y=self.h - 44)
        self.footer("CONFIRM Add score   < > Change game   ALT Detected score   START Sync now   BACKx2 Exit")

    def panel_title(self, title, subtitle=""):
        self.text(title, self.f_h, YELLOW, cx=self.w // 2, y=int(self.h * 0.08))
        if subtitle:
            self.text(subtitle, self.f_norm, DIM, cx=self.w // 2, y=int(self.h * 0.16))

    def draw_game_select(self):
        self.screen.fill(BG)
        self.panel_title("WHICH GAME?", "Scores are saved locally first, then sent home.")
        items = self.game_menu.items
        if not items:
            self.text("No games found - set rom_dirs in config.json", self.f_norm, RED, cx=self.w // 2, y=int(self.h * 0.4))
        visible, start = self.game_menu.visible()
        y = int(self.h * 0.26); row_h = int(self.h * 0.062)
        x0 = int(self.w * 0.18)
        for i, g in enumerate(visible):
            idx = start + i
            label = g["game"] + (f"  ·  {g['system']}" if g.get("system") else "")
            if idx == self.game_menu.index:
                self.pg.draw.rect(self.screen, PANEL2, (x0 - 16, y - 4, int(self.w * 0.64), row_h - 4), border_radius=8)
                self.text(">", self.f_norm, YELLOW, x=x0 - 46, y=y)
                self.text(fit_text(self.f_norm, label, int(self.w * 0.60)), self.f_norm, YELLOW, x=x0, y=y)
            else:
                self.text(fit_text(self.f_norm, label, int(self.w * 0.60)), self.f_norm, TEXT, x=x0, y=y)
            y += row_h
        self.footer("▲ ▼ Choose game   CONFIRM Select   BACK Return to board")

    def draw_player(self):
        self.screen.fill(BG)
        game = fit_text(self.f_h, self.sel_game.get("game", ""), self.w - 120)
        self.panel_title("WHO'S PLAYING?", f"{game}  ·  pick a recent player or start new")
        visible, start = self.player_menu.visible()
        y = int(self.h * 0.28); row_h = int(self.h * 0.075); x0 = int(self.w * 0.26)
        for i, item in enumerate(visible):
            idx = start + i
            label = item.get("label", "")
            if item.get("kind") == "recent":
                label = label + "  ·  " + item.get("sub", "")
            if idx == self.player_menu.index:
                self.pg.draw.rect(self.screen, PANEL2, (x0 - 16, y - 4, int(self.w * 0.52), row_h - 4), border_radius=8)
                self.text(">", self.f_norm, YELLOW, x=x0 - 46, y=y)
                self.text(fit_text(self.f_norm, label, int(self.w * 0.48)), self.f_norm, YELLOW, x=x0, y=y)
            else:
                self.text(fit_text(self.f_norm, label, int(self.w * 0.48)), self.f_norm, TEXT, x=x0, y=y)
            y += row_h
        self.footer("▲ ▼ Choose   CONFIRM Select   START Just the score   BACK Back")

    def draw_char(self):
        self.screen.fill(BG)
        self.panel_title("PICK YOUR CHARACTER", "This is your player picture if you skip initials.")
        cols = self.char_picker.cols
        cell_w = int(self.w * 0.16); cell_h = int(self.h * 0.17)
        x0 = self.w // 2 - (cell_w * cols) // 2; y0 = int(self.h * 0.27)
        for idx, (cid, glyph, label) in enumerate(CHARACTERS):
            row, col = divmod(idx, cols)
            x = x0 + col * cell_w; y = y0 + row * cell_h
            if idx == self.char_picker.index:
                self.pg.draw.rect(self.screen, YELLOW, (x + 8, y + 8, cell_w - 16, cell_h - 16), border_radius=14, width=4)
                self.pg.draw.rect(self.screen, PANEL2, (x + 12, y + 12, cell_w - 24, cell_h - 24), border_radius=12)
            self.text(glyph, self.f_big, CYAN, cx=x + cell_w // 2, y=y + int(cell_h * 0.16))
            self.text(label.upper(), self.f_small, TEXT, cx=x + cell_w // 2, y=y + int(cell_h * 0.62))
        self.footer("< > ▲ ▼ Choose   CONFIRM Select   START Skip character   BACK Back")

    def draw_initials(self):
        self.screen.fill(BG)
        self.panel_title("YOUR INITIALS", "▲ ▼ cycle letter   < > move slot   (blank = use character)")
        glyph = GLYPH_BY_ID.get(CHARACTERS[self.char_picker.index][0], "") if self.char_id_selected else ""
        if glyph:
            self.text(glyph, self.f_big, CYAN, cx=self.w // 2, y=int(self.h * 0.27))
        y = int(self.h * 0.42)
        ed = self.initials_ed
        slot_w = int(self.w * 0.11)
        x0 = self.w // 2 - (slot_w * len(ed.slots)) // 2
        for i, ch in enumerate(ed.slots):
            x = x0 + i * slot_w
            if i == ed.cursor:
                self.pg.draw.rect(self.screen, YELLOW, (x + 6, y - 8, slot_w - 12, int(self.h * 0.16)), border_radius=12, width=4)
            disp = ch if ch != " " else "·"
            self.text(disp, self.f_big, YELLOW if i == ed.cursor else TEXT, cx=x + slot_w // 2, y=y)
        self.footer("CONFIRM Next   START Done (skip rest)   BACK Back")

    def draw_score(self):
        self.screen.fill(BG)
        game = fit_text(self.f_h, self.sel_game.get("game", ""), self.w - 120)
        self.panel_title("YOUR SCORE", f"{game}  ·  ▲ ▼ change digit   CONFIRM add digit")
        self.text(self.score_ed.display(), self.f_big, YELLOW, cx=self.w // 2, y=int(self.h * 0.38))
        self.text("= " + format_score(self.score_ed.value()), self.f_h, CYAN, cx=self.w // 2, y=int(self.h * 0.52))
        self.footer("CONFIRM / > Add digit   < / BACK Delete digit   START Done")

    def draw_summary(self):
        self.screen.fill(BG)
        self.panel_title("CONFIRM SCORE", "")
        char_id = CHARACTERS[self.char_picker.index][0] if self.char_id_selected else ""
        glyph = GLYPH_BY_ID.get(char_id, "")
        who = (glyph + " " if glyph else "") + player_display_name(self.initials_ed.text(), char_id)
        score = self.pending_score if self.flow == "pending" else self.score_ed.value()
        lines = [
            (who, self.f_big, YELLOW),
            (fit_text(self.f_h, self.sel_game.get("game", ""), self.w - 160), self.f_h, TEXT),
            (format_score(score), self.f_big, CYAN),
        ]
        if self.sel_game.get("system"):
            lines.append((self.sel_game["system"].upper(), self.f_small, DIM))
        lower = {str(g).lower() for g in self.cfg.get("lower_is_better_games", []) or []}
        if self.sel_game.get("game", "").lower() in lower:
            lines.append(("LOWER IS BETTER", self.f_small, PINK))
        y = int(self.h * 0.28)
        for txt, font, color in lines:
            self.text(txt, font, color, cx=self.w // 2, y=y)
            y += int(self.h * 0.13)
        self.footer("CONFIRM Save score   BACK Change it")

    def draw_pending(self):
        self.screen.fill(BG)
        self.panel_title("DETECTED SCORES", "Read from a save file - claim it or discard it.")
        items = self.pending_menu.items
        visible, start = self.pending_menu.visible()
        y = int(self.h * 0.28); row_h = int(self.h * 0.075); x0 = int(self.w * 0.16)
        for i, p in enumerate(visible):
            idx = start + i
            label = f"{p['game']}  ·  {format_score(p['score'])}"
            color = YELLOW if idx == self.pending_menu.index else TEXT
            if idx == self.pending_menu.index:
                self.pg.draw.rect(self.screen, PANEL2, (x0 - 16, y - 4, int(self.w * 0.68), row_h - 4), border_radius=8)
                self.text(">", self.f_norm, YELLOW, x=x0 - 46, y=y)
            self.text(fit_text(self.f_norm, label, int(self.w * 0.64)), self.f_norm, color, x=x0, y=y)
            y += row_h
        self.footer("CONFIRM Claim this score   ALT Discard   BACK Board")

    def draw(self):
        st = self.state
        if st == "board": self.draw_board()
        elif st == "game": self.draw_game_select()
        elif st == "player": self.draw_player()
        elif st == "char": self.draw_char()
        elif st == "initials": self.draw_initials()
        elif st == "score": self.draw_score()
        elif st == "summary": self.draw_summary()
        elif st == "pending_list": self.draw_pending()
        if self.toast and time.time() < self.toast_until:
            tw = int(self.w * 0.6)
            x = (self.w - tw) // 2; y = int(self.h * 0.70)
            self.pg.draw.rect(self.screen, PANEL2, (x, y, tw, int(self.h * 0.09)), border_radius=12)
            self.pg.draw.rect(self.screen, YELLOW, (x, y, tw, int(self.h * 0.09)), border_radius=12, width=3)
            self.text(fit_text(self.f_norm, self.toast, tw - 30), self.f_norm, TEXT, cx=self.w // 2, y=y + int(self.h * 0.025))
        self.pg.display.flip()

    def attract_tick(self):
        if self.state != "board":
            return
        attract = self.cfg.get("attract", {}) or {}
        idle = float(attract.get("idle_seconds", 45))
        cycle = float(attract.get("cycle_game_seconds", 6))
        games = self.store.games()
        if len(games) > 1 and time.time() - self.last_action > idle \
                and time.time() - self.last_cycle > cycle:
            self.board_game_idx = (self.board_game_idx + 1) % len(games)
            self.board_offset = 0
            self.last_cycle = time.time()

    def run(self):
        while self.running:
            actions = self.poll_actions()
            if actions:
                if "confirm" in actions and self.state != "summary":
                    self.play_tone(880, 0.07)
                elif "back" in actions:
                    self.play_tone(240, 0.08)
                elif "alt" in actions:
                    self.play_tone(660, 0.07)
                elif "start" in actions:
                    self.play_tone(520, 0.07)
                try:
                    self.handle(actions)
                except Exception as exc:  # never strand players on a crash screen
                    print(f"ui error: {exc}", flush=True)
                    self.state = "board"
                    self.toast_msg(f"Error: {exc}", 4)
            self.attract_tick()
            self.draw()
            self.clock.tick(30)
        self.close()


def run_calibrate(pg, fullscreen=False):
    pg.init()
    pg.joystick.init()
    pg.display.set_mode((900, 500))
    try:
        font = make_font(pg, 26)
        small = make_font(pg, 20)
    except Exception:
        font = pg.font.Font(None, 30); small = pg.font.Font(None, 24)
    last = "Press any joystick button / d-pad / stick / key…  (Esc quits)"
    print(last, flush=True)
    clock = pg.time.Clock()
    while True:
        for ev in pg.event.get():
            if ev.type == pg.QUIT:
                return
            desc = None
            if ev.type == pg.KEYDOWN:
                if ev.key == pg.K_ESCAPE: return
                desc = f"KEY {pg.key.name(ev.key)}"
            elif ev.type == pg.JOYBUTTONDOWN: desc = f"JOY{ev.joy} BUTTON {ev.button}"
            elif ev.type == pg.JOYBUTTONUP: desc = f"JOY{ev.joy} BUTTON {ev.button} up"
            elif ev.type == pg.JOYHATMOTION: desc = f"JOY{ev.joy} HAT {ev.hat} = {ev.value}"
            elif ev.type == pg.JOYAXISMOTION and abs(ev.value) > 0.5: desc = f"JOY{ev.joy} AXIS {ev.axis} = {ev.value:.2f}"
            elif ev.type == pg.JOYDEVICEADDED: desc = f"JOY ADDED {ev.device}"
            if desc:
                last = desc; print(desc, flush=True)
        screen = pg.display.get_surface()
        screen.fill(BG)
        for i, txt in enumerate(["INPUT CALIBRATION - match this to config.json input:",
                                 last,
                                 "confirm/back/alt/start buttons, dpad_buttons up/down/left/right",
                                 "Hat + axes also work without config. Esc quits."]):
            surf = font.render(txt, True, YELLOW if i == 1 else TEXT) if i < 2 else small.render(txt, True, DIM)
            screen.blit(surf, (30, 60 + i * 52))
        pg.display.flip()
        clock.tick(30)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Arcade Scoreboard cabinet UI")
    parser.add_argument("--config", default=None)
    parser.add_argument("--windowed", action="store_true", help="don't go fullscreen (dev testing)")
    parser.add_argument("--calibrate", action="store_true", help="print joystick events for mapping")
    parser.add_argument("--once", action="store_true", help="headless smoke check: init store, print counts, exit")
    args = parser.parse_args(argv)
    config_path = args.config or str(HERE / "config.json")
    cfg = load_config(config_path)
    store = ScoreStore(resolve_db(cfg, config_path))
    if args.once:
        print({"counts": store.counts(), "games": store.games()[:5],
               "pending": store.pending_count(),
               "rom_games_scanned": len(scan_rom_games(cfg.get("rom_dirs", {}) or {}))})
        return 0
    try:
        import pygame
    except ImportError:
        print("pygame is not installed. On Arch:  sudo pacman -S python-pygame", file=sys.stderr)
        print("Dev PC:  pip install pygame", file=sys.stderr)
        return 2
    pygame.init()
    if args.calibrate:
        try:
            run_calibrate(pygame)
        finally:
            pygame.quit()
        return 0
    app = CabinetApp(pygame, cfg, store, fullscreen=not args.windowed)
    try:
        app.run()
    finally:
        app.close()
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
