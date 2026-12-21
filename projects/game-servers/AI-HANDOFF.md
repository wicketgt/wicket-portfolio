# Handoff note for an AI assistant on this PC

Read this before touching the game server. Live-verify everything â€” this
file is a snapshot from 2026-12-15, not ground truth.

## How to connect

Use `ssh-server.ps1` in this folder (Windows PowerShell, Posh-SSH):

```powershell
# Human interactive (secure prompt):
.\ssh-server.ps1 -Command "uptime; docker ps -a"

# AI non-interactive: the owner supplies the password for that session.
# It is NOT stored in the script. Do not hardcode or save it anywhere.
.\ssh-server.ps1 -Password "<owner-supplied>" -Command "uptime"
```

- Server: `<game-server-hostname>`, Arch Linux, LAN `<classroom-lan-server-ip>`, user `<server-user>`
  (groups: `wheel`, `docker`), SSH port 22.
- Windows OpenSSH (`ssh.exe`) cannot take a piped password â€” that's why the
  script uses Posh-SSH. The script installs Posh-SSH per-user if missing.

## Read this first on the server

`~/SERVER-ADMIN-LOG.txt` â€” the admin change log. Read it before changing
anything, and **append an entry every time you disable/stop/change a
service**: date, what, why, files changed, backup location, verification,
undo steps. Never write passwords into that log (or any file).

## Current state (2026-12-15, verify live)

- KDE Plasma desktop runs on the console with **autologin** for `<server-user>`
  (physical console only; SSH/sudo still need the password).
- **Sleep/suspend/hibernate disabled** at systemd level (targets masked,
  logind drop-in) and in KDE (PowerDevil never suspend / screen stays on,
  screen locker autolock off). This is intentional â€” don't "fix" it.
- **Luanti/VoxeLibre clone server is back ON with autostart enabled**
  (`restart: unless-stopped` in `~/luanti/compose.yml`). The owner reversed
  the earlier make-room decision on 2026-12-15 (32 GiB RAM). Halo CE
  (`~/halo-ce`, Docker host networking, UDP 2302/2303) also autostarts now,
  as does GMod (`gmod.service`). The owner's friend is working on a GMod
  server in `~/gmod-server` â€” do not disrupt his work; all three coexist.
  - World/config untouched in `~/luanti/`; backups in `~/backups/`.
  - To re-enable later: restore restart policy if wanted, then
    `cd ~/luanti && docker compose up -d` (port 30000/UDP).
- Real Minecraft (Paper/vanilla) was **never installed or launched**.
  If the owner asks to set it up: authentication stays **ON**, paid copies
  only. Do not configure cracked servers or authentication bypass
  (e.g. offline mode for unlicensed clients), even for LAN/education â€”
  that was already researched and refused on 2026-12-15.
- Known past issue (already handled): a Docker `internal: true` network
  experiment broke host port publishing and was rolled back. Details and
  backups are logged in `~/SERVER-ADMIN-LOG.txt`.

## Working rules

- The owner is on a classroom LAN; local connections only, no VPN needed.
- Confirm before destructive or hard-to-undo actions. A vague "mhm" is
  not consent to change the server â€” ask explicitly.
- When in doubt, do read-only checks first, make a backup, verify after
  the change, and log it.
- Keep secrets out of files, notes, and logs. The owner supplies
  credentials per session in chat.
