# Classroom Game Servers

A classroom game-server stack I set up and administer on a spare
Arch Linux PC, built with the help of Muse (AI pair-programming):
an AI assistant drove the terminal/SSH, screenshots, and scripting
while I made the decisions, supplied credentials per-session, and
verified everything live on the machine.

> **Public-copy note:** IP addresses, usernames, passwords, session
> IDs, and SSH key details have been redacted from this public copy.
> The live server is on a classroom LAN only and is not reachable
> from the internet. Admin scripts here prompt for credentials —
> no secrets are stored in this repo.

## What's running
- **Minecraft (Paper 1.16.5)** — survival server on Java 11,
  `paper.service` under systemd (2G–6G heap), plus a SkinsRestorer plugin
- **Garry's Mod** — `srcds` sandbox server (gm_construct), systemd service
- **Halo CE** — Custom Edition server in Docker (Wine-based image)
- **Luanti / VoxeLibre** — Docker Compose server, autostart on boot
- **Join-guide web page** — lightweight HTTP server on the LAN
  (`game-servers-join-guide.md` / `.html`) so classmates can look up
  how to connect

All four game services autostart and were live-verified; ports and
versions are documented in the join guide (addresses redacted here).

## Highlights / skills demonstrated
- **Classroom network labs (see `PORTFOLIO.md`):** Cisco ASA
  firewall policy (zones, NAT, ACLs, packet-tracer verification),
  a Proxmox VE host running the DMZ web server as an LXC
  container over VLAN trunks, Apache HTTPS + hardening, and
  scoped Windows Firewall rules — all logged with before/after
  config backups
- **Linux server administration (Arch):** systemd services
  (enabled, restart policies, `SuccessExitStatus` fix for graceful
  stops), sleep/suspend hard-disabled for a classroom server,
  file-permission hygiene (`700`/`600` on `~/.ssh`)
- **Containers:** Docker for Halo CE and Luanti; diagnosed and
  rolled back a Docker `internal: true` networking experiment that
  broke host port publishing
- **Game server configs:** PaperMC tuning, GMod `server.cfg`
  sandbox setup, Halo CE 1.0.10 dedicated server, Luanti world/config
- **Automation/Scripting:** a PowerShell + Posh-SSH helper
  (`ssh-server.ps1`) for password-based remote administration from
  Windows, and Python HTTP tooling (see `arcade-scoreboard/`)
- **Arcade scoreboard** (`arcade-scoreboard/`): a Python cabinet
  client + score server with token-authenticated sync, a web UI,
  and a test suite — built for an arcade cabinet setup
- **SSH key auth done right:** migrated from password login to
  per-device ed25519 keys after a fail2ban-style lockout
  (3 failed logins = locked account) — learned it live, then
  verified key-only (`BatchMode`) access before re-locking
  password auth. Keys/passwords are never committed.
- **Change discipline:** read-only verification first, backups
  before changes, and an append-only admin log
  (date / what / why / files / backup / undo steps) — see
  `AI-HANDOFF.md` and `LIVE-SNAPSHOT-2026-12-21.md`

## Contents
- `PORTFOLIO.md` — resume-style summary of classroom work:
  Cisco ASA firewall labs, Proxmox VE, game servers, Windows
  firewalling/RustDesk, and the arcade scoreboard (redacted)
- `game-servers-join-guide.md` / `.html` — class join guide
  (public copy: addresses/passwords redacted)
- `LIVE-SNAPSHOT-2026-12-21.md` — live-verified state snapshot
- `AI-HANDOFF.md` — operating rules for an AI assistant on the server PC
- `ssh-server.ps1` — Posh-SSH remote-admin helper (prompts; stores nothing)
- `arcade-scoreboard/` — arcade scoreboard client/server + tests

## Working with an AI assistant (the Muse part)
The workflow used through this project: the AI takes screenshots,
reads terminal output, runs read-only checks over SSH, and proposes
changes; the human approves anything destructive, supplies
credentials only for the session, and confirms results on the
machine. Failures (port conflicts, an account lockout, a broken
Docker network) were diagnosed from logs and rolled back with
backups — see the snapshot and handoff notes.
