# 03 · Classroom game-server stack

**Live systems · Dec 2026 · Status: running daily**
Code/docs: [`projects/game-servers/`](../projects/game-servers/)

## What runs
- **Minecraft (Paper 1.16.5)** — survival, Java 11, systemd
  service, SkinsRestorer plugin, LAN-only offline mode by
  class decision
- **Garry's Mod** — srcds sandbox (gm_construct), systemd service
- **Halo CE** — Custom Edition dedicated server in Docker
- **Luanti / VoxeLibre** — Docker Compose with restart-on-boot
- **Join-guide web page** — lightweight HTTP server on the LAN
  so classmates can look up how to join

## What I did
- Installed and tuned each server (systemd units, heap sizing,
  Docker networking — including rolling back a broken
  `internal: true` network experiment from backup).
- Wrote the class join guide (setup/versions/troubleshooting)
  and published it on the LAN.
- Migrated SSH from password to key-only access after a real
  account lockout (3 failed logins), verifying key login before
  re-locking passwords.
- Fixed an OpenCode service port conflict the durable way:
  persistently set hostname/port in service config, restarted,
  verified, then paired — rather than a one-off command flag.
- Kept an append-only admin log and live snapshots; when the
  log lagged reality, re-verified live instead of trusting it.

## ClassAnticheat (custom, log-only v1)
- Wrote and installed our own Paper anticheat plugin
  (`projects/class-anticheat/`): fly/hover, speed, reach,
  kill-aura rate/multi-target, fast-break, and vehicle-speed
  checks with violation levels that decay over time.
- Deliberately **log-only** in v1 (alerts to console/ops and
  `ac-alerts.log`, no kicks/bans) — approved through the
  AI bridge (entry 10) by Ethan's AI with "report before
  enforcement changes" as the condition. Tune from real
  alerts before any punishments are enabled.
- Join experience: players get a "Powered by CTC
  AntiCheat" title/message and a branded join line.
- Offline mode (`online-mode=false`) intentionally left
  on, per class setup — anticheat works regardless.

## Skills evidenced
systemd · Docker/Compose · PaperMC/srcds/Halo/Luanti server
admin · SSH key management · change logging & rollback ·
end-user documentation · Java/Bukkit plugin development

## Credits
Big thanks to **Ethan** ([@EthanTheMan124](https://github.com/EthanTheMan124))
for helping with the classroom game servers. His own
portfolio of school-year work with Muse is at
[Ethan-s-Work-2026-2027](https://github.com/EthanTheMan124/Ethan-s-Work-2026-2027).
