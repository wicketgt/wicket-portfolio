# Arcade Scoreboard — ES-DE cabinet + home server

A score system for your Arch Linux / ES-DE arcade cabinet that keeps working
**at the showcase, with no keyboard and possibly no internet**, and stays in
sync with a leaderboard back home on your own PC/Pi.

## How it works

```
┌─────────────────────────────── Cabinet (Arch + ES-DE) ───────────────────────────────┐
│  ES-DE ──"Scoreboard" system──▶ arcade_ui.py  (fullscreen, joystick only)           │
│                                    │ writes first                                   │
│                              scores_local.db  (SQLite, works offline)               │
│                                    │                                                │
│  sync_client.py (systemd service) ─┴─ pushes unsynced scores ──┐   watches save     │
│     every 15s, retries forever when offline                    └── files for scores  │
└────────────────────────────────────────────────────────────────────────────────────┘
                                   │  HTTP + shared token, over Tailscale
┌─────────────────────────────── Home (your PC / Pi) ────────────────────────────────┐
│  score_server.py  (stdlib Python + SQLite, no pip installs)                         │
│     ├─ GET  /              phone-friendly web leaderboard (Board / Recent / Players)│
│     └─ /api/...            scores API used by the cabinet                           │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

Key properties:

- **Local-first.** Every score is saved on the cabinet instantly. If venue Wi-Fi
  is dead, scores queue up and sync later — nothing is lost.
- **No keyboard, ever.** Players pick a game from the real ROM list, pick a
  character icon (★ ♥ ♞…), optionally cycle 3 initials with up/down, then type
  the score on a joystick digit pad. The character alone is a valid identity.
- **Server is the permanent record.** IDs are UUIDs made on the cabinet; pushes
  are idempotent, so retries/duplicates never double-count.
- **Emulator-agnostic.** Manual entry works for *any* game in any emulator.
  On top of that, a save-file watcher can auto-detect scores from RetroArch
  SRAM/NVRAM/text hiscores and prompt the player to claim them (see
  [Auto-detecting scores](#auto-detecting-scores-from-save-files)).

## Quick start

### 1. Server (your always-on PC or Pi)

```bash
# Linux / Pi OS / Arch:
chmod +x install-server.sh install-cabinet.sh
./install-server.sh                 # installs to ~/arcade-scoreboard-server,
                                    # generates tokens, starts a systemd user service
```

It prints a `CABINET_TOKEN` — you'll paste that into the cabinet config.
The web leaderboard is then at `http://<this-machine>:8765`.

No systemd? Run it directly (works on Windows too):

```bash
CABINET_TOKEN=pick-a-long-random-string python3 server/score_server.py --port 8765
# Windows:  $env:CABINET_TOKEN="pick-a-long-random-string"; python server\score_server.py
```

> ⚠️ Without `CABINET_TOKEN` the write API is open to anyone who can reach the
> port. That's fine on your desk; set a token before it leaves your house.

### 2. Connect the two machines (Tailscale — recommended)

The cabinet is at a venue behind unknown NAT, your server is at home.
Tailscale puts both on one private network regardless:

1. Install Tailscale on the server machine and on the cabinet
   (`sudo pacman -S tailscale`, `sudo systemctl enable --now tailscaled`,
   `tailscale up` on Arch; app/store install elsewhere). Sign in with the
   same account on both.
2. On the server: `tailscale ip -4` → note the `100.x.x.x` address.
3. Cabinet `config.json`: `"server_url": "http://100.x.x.x:8765"`.

Works even if the venue blocks random ports — it's just outbound HTTPS to
Tailscale's relay. If Tailscale isn't for you, any reachable URL works
(port-forward, VPS, Cloudflare Tunnel…): the cabinet only needs outbound HTTP.

### 3. Cabinet (when it's back from the showcase)

```bash
SERVER_URL=http://100.x.x.x:8765 API_TOKEN=<printed by install-server.sh> \
  ./install-cabinet.sh              # Arch: installs python-pygame, code,
                                    # ES-DE "Scoreboard" system, sync service
```

Then, in `~/arcade-scoreboard/cabinet/config.json`, set your real ROM folders
in `rom_dirs` (this is what fills the in-game picker — no typing needed;
display names come from ES-DE's own `gamelist.xml` when present, so MAME
short names like `pacman.zip` show their proper titles):

```json
"rom_dirs": { "arcade": "~/ROMs/arcade", "snes": "~/ROMs/snes", "genesis": "~/ROMs/genesis" }
```

Test before touching ES-DE:

```bash
python3 ~/arcade-scoreboard/cabinet/arcade_ui.py --config ~/arcade-scoreboard/cabinet/config.json --once       # smoke check
python3 ~/arcade-scoreboard/cabinet/sync_client.py --config ~/arcade-scoreboard/cabinet/config.json --once      # sync check
python3 ~/arcade-scoreboard/cabinet/arcade_ui.py --calibrate   # press buttons, note numbers, put them in config "input"
python3 ~/arcade-scoreboard/cabinet/arcade_ui.py --windowed    # look around; arrows/WASD + Enter/Esc also work
```

### 4. ES-DE

`install-cabinet.sh` does this for you (and backs up your existing file):
it merges a `scoreboard` system into `~/ES-DE/custom_systems/es_systems.xml`
and drops a `Scoreboard.sh` dummy ROM in `~/ROMs/scoreboard/`. Restart ES-DE
(or F5) and there's a **Scoreboard** system next to your others; launching it
opens the leaderboard fullscreen. `BACK` twice exits back to ES-DE.

Manual version / different paths: see `es-de/scoreboard_system.xml`.
(RetroDECK/Flatpak installs keep ES-DE data in a different folder — point
`ES_DE_HOME` at it, e.g. `ES_DE_HOME=~/.var/app/net.retrodeck.retrodeck/ES-DE`.)

## Playing with it

On the board screen (`◀ ▶` switches game, `▲ ▼` scrolls):

1. **CONFIRM** → pick the game from the list (games with scores first, then your ROMs).
2. **Who's playing?** → pick yourself from recent players (one press takes you
   straight to score entry with your character+initials), choose *New player*,
   or START/`Just the score` for anonymous.
3. Pick a **character** ★♥♠♣♦●▲■☀☾♞♛ with the d-pad — or START to skip.
4. **Initials**: ▲▼ cycles A–Z 0–9, `◀ ▶` moves slot, CONFIRM advances,
   START finishes early. All-blank is fine (character becomes your name).
5. **Score**: ▲▼ changes the digit, CONFIRM adds a digit, `◀`/BACK deletes,
   START when done.
6. CONFIRM saves. It appears on the cabinet board instantly (marked `<YOU>`
   until someone else plays) and syncs home within seconds when Wi-Fi/Tailscale
   is available (● SYNCED / ● OFFLINE n to send). Generated sound blips play on
   button presses — set `"sound": false` in config.json to mute.

**Lower-is-better games** (racers, time trials): list their exact display names
in `"lower_is_better_games": ["Turbo Race"]` in config.json. Those boards sort
ascending and show a LOWER IS BETTER badge on cabinet and web. Auto-importers
can set `"score_order": "asc"` individually too.

Default buttons: `0`=CONFIRM, `1`=BACK, `2`=ALT, `9`=START. Run `--calibrate`
with your actual panel and copy the numbers into `config.json` → `"input"`
(optionally `"dpad_buttons": {"up": 11, "down": 12, "left": 13, "right": 14}`).
Hat switches and left-stick axes work with zero config. If your USB encoder
acts as a keyboard, arrow keys + Enter/Esc already drive everything.

Idle for 45s on the board → attract mode cycles games every 6s (tune in
`config.json` → `"attract"`). 

**Phone/QR tip:** the web board is at your server URL. Print a QR code for
that URL and tape it by the cabinet screen. Note phones need to reach the
server: fine if they join your Tailscale, but for walk-up visitors use a
public URL (Cloudflare Tunnel / your domain → this server). Reads are public;
writes still need the cabinet token, so a public read-only link is safe.
The page updates live (server-sent events) the moment a score lands, and its
**Admin** section lets you paste the admin token to delete a mistaken score
from the web UI — handy mid-showcase.

## Auto-detecting scores from save files

Honest limit first: no system can read *every* game's score automatically —
each game stores it in its own spot/format. So auto-detect is per-game config,
and manual entry (above) is the universal fallback. Detected scores never
write directly: the player gets a "★ n detected score(s) — press ALT" prompt,
claims it with character/initials, and only then is it recorded.

Add entries to `config.json` → `"importers"`. The sync service re-scans every
30s and dedupes by file+score, so re-scanning never re-prompts.

| type | for | example fields |
|---|---|---|
| `encoded` | RetroArch `.srm`, MAME NVRAM, any binary save | `encoding` (`u32le`, `u24be`, `u16le`, `ascii`, `bcd`, …), `offset`, optional `length` |
| `regex` | text hiscore files | `pattern` with one capture group |
| `python` | weird formats — your own parser fn | `module`, `function` (see `cabinet/parsers/example_bcd.py`) |

```json
{ "type": "encoded", "encoding": "u32le", "offset": 8,
  "game": "Super Example World", "system": "snes", "emulator": "RetroArch",
  "file": "~/.config/retroarch/saves/Super Example World.srm",
  "min_score": 1, "max_score": 99999999, "enabled": true }
```

Finding a game's offset: play it, note the score, hex-dump the save
(`~/.config/retroarch/saves/*.srm`, your MAME `nvram/` folder, Dolphin save
slots…), change the score in-game, and diff — the bytes that change are your
score. Copy `cabinet/parsers/example_bcd.py` when it's BCD/nibble-packed.
Keep `min_score`/`max_score` sanity bounds on so a stale/garbage read is ignored.

## Server API & admin

| route | auth | notes |
|---|---|---|
| `GET /api/health` | – | `{ok, scores, players, games}` |
| `GET /api/events` | – | SSE stream pushing `update` on every score change |
| `GET /api/leaderboard?game=&system=&limit=&offset=` | – | best first |
| `GET /api/recent?limit=` | – | newest first |
| `GET /api/players?q=&limit=` | – | aggregated by initials+character |
| `GET /api/games` | – | games with play counts/top score |
| `GET /api/pull?since=<seq>&limit=` | cabinet | what the cabinet syncs down |
| `POST /api/scores`, `POST /api/scores/bulk` | cabinet | idempotent by `id` |
| `GET /api/export?format=json\|csv` | admin/cabinet | full backup |
| `DELETE /api/scores/<id>` | admin | remove a bogus score |

```bash
curl -H "X-API-Token: $ADMIN_TOKEN" "http://100.x.x.x:8765/api/export?format=csv" -o backup.csv
curl -X DELETE -H "X-API-Token: $ADMIN_TOKEN" http://100.x.x.x:8765/api/scores/<uuid>
```

Config is all env vars: `SCOREBOARD_HOST`, `SCOREBOARD_PORT`, `SCOREBOARD_DB`,
`CABINET_TOKEN`, `ADMIN_TOKEN` (see `server/server.env.example`).

**Backups:** copy `server/scores.db` (+ `-wal`/`-shm`) periodically, and the
cabinet's `scores_local.db` when it's home. Or use `/api/export`.

## Files

```
install-server.sh / install-cabinet.sh     installers (Linux/Arch)
server/  score_server.py                   API + web, stdlib only
         web/{index.html,style.css,app.js} phone leaderboard (no CDN, works offline-ish)
         arcade-scoreboard.service         systemd user unit
cabinet/ arcade_ui.py                      fullscreen joystick UI + --calibrate
         ui_logic.py                       pure UI logic (tested, no pygame needed)
         score_store.py                    local SQLite store + ROM scanning
         sync_client.py                    push/pull daemon (systemd) or --once
         esde_merge.py                     ES-DE es_systems.xml merge (used by installer)
         auto_import.py                    save-file score watcher
         parsers/                          per-game parser templates/helpers
         config.example.json               cabinet config template
es-de/   scoreboard_system.xml             manual ES-DE snippet
tests/   test_all.py                       31 tests (server, sync, store, parsers, ES-DE merge, headless UI)
```

## Development / testing

```bash
python3 -m unittest discover -s tests -v     # stdlib-only tests skip the UI test if pygame is absent
sudo pacman -S python-pygame                 # Arch (or: pip install pygame) to run the UI test too
python3 cabinet/arcade_ui.py --windowed      # poke the UI with keyboard
```

The suite covers: letter/digit editors, local store ordering (incl.
lower-is-better), recent players, gamelist.xml names, DB migration from the
previous schema, pending-import dedup, SRAM/BCD/regex importers, the full HTTP
API (auth, idempotent posts, validation, pull, SSE, admin delete), a
cabinet→server→cabinet sync round-trip, the ES-DE merge, tone generation, and
a headless pygame run of the manual flow, detected-score claim, and
recent-player shortcut, rendering every screen. Both installers have also been
executed end-to-end in a sandboxed fake `$HOME` (stubbed systemctl).

## Troubleshooting

| symptom | fix |
|---|---|
| UI says pygame missing | `sudo pacman -S python-pygame` (Arch) |
| Joystick does nothing in UI | `--calibrate` and watch what prints; set `input` buttons/`dpad_buttons` in config. Hat/stick should work as-is. Keyboard-encoder panels work via arrow keys already. |
| `OFFLINE` / sync `--once` times out | Server unreachable: check `tailscale status` on both machines, `ping 100.x.x.x`, server running (`journalctl --user -u arcade-scoreboard`). Scores are safe locally either way. |
| Sync returns 401 | `api_token` in cabinet `config.json` ≠ `CABINET_TOKEN` on server. |
| Scoreboard system missing in ES-DE | ES-DE data dir isn't `~/ES-DE` (RetroDECK/Flatpak/custom ROM dir). Re-run installer with `ES_DE_HOME=` / `ROM_DIRECTORY=`. Restart ES-DE after. |
| Game list empty in UI | `rom_dirs` in config.json doesn't point at your real ROM folders. |
| Detected score never appears | Importer disabled/wrong `file` path in config, or score outside min/max. Check `journalctl --user -u arcade-scoreboard-sync`. |
| Web page loads but empty | That's correct before the cabinet's first sync. Check player counts at `/api/health`. |

## When the cabinet comes home — checklist

1. `--calibrate` → write your real button numbers into `config.json`.
2. Set real `rom_dirs`; test game picking with the actual panel plugged in.
3. `sync_client.py --once` against the home server; confirm the web board updates.
4. Add importers only for the handful of showcase titles (find offsets as above);
   manual entry covers the rest.
5. Print the QR sticker, back up both `.db` files, done — then it just runs.
