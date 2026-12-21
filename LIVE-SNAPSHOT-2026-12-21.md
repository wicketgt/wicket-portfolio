# Server snapshot — 2026-12-21 (live-verified, public copy)

Snapshot taken from live SSH checks — not copied from older notes.
Public copy: hostnames, IPs, usernames, and key details are redacted.

## Access model
- SSH is key-based (ed25519, per-device keys). Password login was
  locked down after a lockout lesson (3 failed logins locks the
  account); key-only access was verified before re-locking.
- No credentials, private keys, or session tokens are published
  in this repo — ever.

## Server state at scan time (up ~3 days, no failed units)
- Arch Linux classroom PC, ~31 GiB RAM (light use), disk ~5% used
- Sleep/suspend/hibernate intentionally disabled at systemd and
  desktop level so game servers don't sleep mid-session

## Games — all live
- **Minecraft Paper 1.16.5** — `paper.service` (systemd, enabled),
  Java 11, 2G–6G heap, survival, MOTD "Class Paper 1.16.5 Survival (LAN)"
  - `online-mode=false` is intentional on this LAN-only server
    (class decision), with the SkinsRestorer plugin installed
  - RCON enabled for local administration
- **Garry's Mod** — `gmod.service` (systemd, enabled), srcds
  sandbox on gm_construct, 16 max players
- **Halo CE** — Docker container, host networking, running
- **Luanti / VoxeLibre** — Docker Compose, `restart: unless-stopped`
- **Join-guide web page** — lightweight HTTP server on the LAN,
  verified HTTP 200

## Notes / lessons baked in
- A Docker `internal: true` network experiment once broke host
  port publishing; it was rolled back from backup and logged.
- An OpenCode service port conflict was fixed by persistently
  changing the service hostname/port config (not a one-off flag) —
  the same "set, restart, verify, pair" pattern as the SSH work.
- Admin log on the server is append-only; this snapshot exists
  because the log lagged behind live changes (SkinsRestorer,
  RCON, offline-mode) — live verification beats stale notes.
