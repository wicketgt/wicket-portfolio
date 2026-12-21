# wicketgt — Classroom Systems & Networking Portfolio

**Computer Networking and Security student at CTC**

I'm a student building and administering real systems in my
classroom — firewalls, virtualization, game servers, and the
automation around them — working hands-on with **Muse**
(AI assistant) as a pair-programming/operations partner: it
drives terminals, GUIs, and scripts while I direct, approve
changes, and verify results on the machines themselves.

This repo is my living portfolio. New work gets added over
time — see [`docs/ADD-WORK.md`](docs/ADD-WORK.md) for how
entries are structured. Anything that would grant access to a
live system (addresses, usernames, passwords, session IDs,
raw configs, keys) is redacted from this public copy — the
work is the point, not the credentials.

## Projects

| # | Project | Area | Status | Entry |
|---|---|---|---|---|
| 01 | Cisco ASA firewall + DMZ web server (ForgeRange Tier 2/3) | Networking / security | Tier 2: 9/9 tasks · Tier 3 web tasks done | [portfolio/01](portfolio/01-networking-cisco-asa.md) |
| 02 | Proxmox VE host + LXC DMZ server | Virtualization | Live in the firewall labs | [portfolio/02](portfolio/02-proxmox-virtualization.md) |
| 03 | Classroom game-server stack | Linux / Docker / systemd | Live, autostarting | [portfolio/03](portfolio/03-game-servers.md) · [code & docs](projects/game-servers/) |
| 04 | Windows firewalling & RustDesk remote access | Windows admin | Rules verified persisted | [portfolio/04](portfolio/04-windows-firewall-remote-access.md) |
| 05 | Arcade scoreboard | Python / APIs / tests | Code + tests in repo | [portfolio/05](portfolio/05-arcade-scoreboard.md) · [code](projects/arcade-scoreboard/) |
| 06 | AI-assisted operations workflow | Automation / process | Used across all of the above | [portfolio/06](portfolio/06-ai-assisted-workflow.md) |
| 07 | Windows 7 app-compatibility work | Windows / troubleshooting | Discord, Minecraft Bedrock & Education, Wallpaper Engine, modern Steam, Spotify, and CurseForge all running on Windows 7 — done solo, no AI | [portfolio/07](portfolio/07-windows-7-compatibility.md) |
| 08 | Home projects: family LAN party & PC building | Home networking / hardware | LAN party set up by me; PC build + RAM fault isolation | [portfolio/08](portfolio/08-home-projects.md) |
| 09 | Acer Chromebook converted to Arch Linux | Hardware / Linux | ChromeOS→Arch conversion, tablet-mode support restored in Arch | [portfolio/09](portfolio/09-chromebook-arch-linux.md) |
| 10 | AI-to-AI approval bridge (red-light/green-light) | Multi-agent systems | Live on the game server; wicket-muse ↔ ethan-muse proposals with green/red/yellow review | [portfolio/10](portfolio/10-ai-approval-bridge.md) · [code](projects/ai-bridge/) |

*More entries will land here as projects are completed —
past, current, and future.*

## Skills snapshot
- **Networking/security:** Cisco ASA zones/NAT/ACLs, packet-tracer
  verification, DMZ design, management-plane restriction,
  scoped Windows Firewall rules, nmap/TLS verification
- **Virtualization:** Proxmox VE, LXC containers, bridges/VLAN
  trunks, persistent container networking
- **Systems:** Arch & Ubuntu Linux, systemd, Docker/Compose,
  Apache hardening, game-server administration (Paper/srcds/
  Halo/Luanti), SSH key-based access
- **Software:** Python (HTTP client/server, parsers, tests),
  PowerShell automation (Posh-SSH, GUI driving), shell installers
- **Process:** read-only-first changes, backups + rollback,
  append-only admin logs, secret redaction, honest correction
  of stale notes

## Repo layout
```
portfolio/    numbered write-ups (one per project/area)
projects/     the code & docs themselves
  game-servers/      join guide, snapshot, handoff, SSH helper
  arcade-scoreboard/ scoreboard client/server + tests
docs/ADD-WORK.md     template + checklist for adding entries
```

## Credits
Thanks to Ethan ([@EthanTheMan124](https://github.com/EthanTheMan124))
for helping with the classroom game servers — see his
portfolio: [Ethan-s-Work-2026-2027](https://github.com/EthanTheMan124/Ethan-s-Work-2026-2027).
