# Portfolio — classroom systems & networking work

Things I built, configured, and verified in my classroom,
with Muse (AI assistant) doing terminal/GUI operations while I
directed, approved changes, and checked results. Details that
would grant access to any live system (addresses, usernames,
passwords, session IDs, raw firewall configs) are intentionally
omitted from this public copy — the work itself is the point.

---

## 1. Cisco ASA firewall + DMZ web server — ForgeRange Tier 2/3
**Team project ("The Unauthorized Aliens"), Dec 2026**

- Worked on a **Cisco ASA (FPR-1010 class, ASA 9.20)** firewall
  guarding a three-zone lab network — inside (office), DMZ, and
  outside — plus a separate management interface reachable only
  from trusted classroom networks.
- Documented the full policy as a rule sheet before touching
  anything: security levels per zone, **NAT** (dynamic PAT for
  inside/DMZ egress + static NAT publishing the DMZ web server),
  and inbound **ACLs**:
  - outside → DMZ web server: HTTP/HTTPS only, everything else
    implicit-deny (SSH from outside is dropped)
  - DMZ → inside: denied except ICMP — the DMZ host can reach
    the internet but **cannot** reach the office network over TCP
  - management: SSH/ASDM console restricted to inside +
    management networks; no telnet permits; local AAA auth
- Verified policy with ASA **packet-tracer** simulated flows
  (allowed vs. dropped paths) plus real ping/curl tests.
- Captured **BEFORE/AFTER running-config backups with matching
  checksums** — the ASA template was deliberately left unchanged;
  instead the DMZ host was aligned to the template (see §2).
- Log discipline: full PuTTY session logs + a timestamped work
  log for every test, including mistakes caught and corrected
  (e.g. a command typed while the wrong console window had focus
  — re-run after focusing the right window; a misclicked
  "Remove" in a network dialog, cancelled and verified intact).

**Tier 3 (front page):** installed/confirmed Apache on the DMZ
box, wrote a starter page by hand, then replaced it with the
team company front page ("secure networks and web hosting").
Hardened it: `ServerTokens Prod` (no version banner),
`TraceEnable Off`, no directory indexes (verified 403),
no symlink following, `mod_status` disabled, and a path-walk
test (`/../../etc/passwd` → 400, nothing leaked). Host firewall
(UFW): default-deny inbound, web ports open, SSH only from the
inside network. Also filed an honesty correction in the log:
items that were pre-existing template/Tier-2 evidence were
unticked rather than claimed as freshly completed
(Tier 3 fresh completions: use-the-box, starter site, company
site, lockdown, write-up).
**Outcome:** Tier 2 build tasks 9 of 9 done (teacher sign-off
pending at the time); Tier 3 web-box tasks completed and
documented as above.

## 2. Proxmox VE virtualization (the DMZ host)
- The DMZ web server is an **Ubuntu LXC container on a Proxmox VE
  host**, attached to the DMZ VLAN through a bridged network with
  VLAN tagging; the ASA sees the same VLANs over an 802.1Q trunk
  to the Proxmox bridge (inside / DMZ / outside tags).
- Diagnosed an addressing mismatch: the container's IP didn't
  match the address the ASA's DMZ-web object expected (ping
  0/5). Fix, in order: add the correct address live → verify
  (ping 5/5, HTTP 200) → make it persistent in the container's
  Proxmox network config → reboot the container → re-verify
  (single correct address, Apache enabled at boot, still serving).
- Enabled **HTTPS** on the box (ssl module + default-SSL site),
  installed **nmap** and ran self-scans proving service ports
  bind correctly (mail/DNS loopback-only; SSH not reachable from
  outside per firewall policy).

## 3. Classroom game-server stack — live, daily-use systems
See `README.md` / `LIVE-SNAPSHOT-2026-12-21.md` for the current
state. In short: Minecraft Paper, Garry's Mod (srcds), Halo CE
and Luanti (both Docker), all systemd/Docker-autostarted on an
Arch host, plus a LAN join-guide web page. Includes the SSH
migration to key-only auth after a real account lockout, and a
persistently-configured service port change to work around a
port conflict — set, restart, verify, document.

## 4. Windows host firewalling & remote-access tooling
- Created **scoped Windows Firewall rules** (elevated) allowing
  inbound traffic only from the Tailscale CGNAT range — e.g. an
  AI-tooling service port and RustDesk's port (TCP+UDP) — instead
  of opening holes to the whole LAN/internet, and verified the
  persisted rules report back clean.
- Set up **RustDesk** on a school PC: service installed and set
  to automatic, direct-access config written, tailnet-only
  firewall rules created; iterated through stuck-process/config
  troubleshooting loops (documented in the on-machine logs).
- Configured a Windows AI-service to bind to its tailnet
  address on a chosen port (persistent `service set`
  hostname/port pattern, mirrored from a known-good machine),
  so other machines on the tailnet can reach it while the LAN
  and internet cannot.

## 5. Arcade scoreboard (code + tests, in this repo)
`arcade-scoreboard/` — a Python score-sync system for an arcade
cabinet: cabinet client that imports emulator save files,
a token-authenticated score server, a web UI, install scripts,
and an automated test suite. Tokens are generated per-install
and examples use placeholders only.

## 6. AI-assisted operations workflow
Built a small PowerShell UI-automation toolkit (click / type /
key / scroll / screenshot) to operate GUI consoles reliably,
and a screenshot→verify loop for every change: read-only checks
first, backups before edits, explicit approval for destructive
steps, and an append-only admin log (date / what / why / files /
backup / undo). Credentials are supplied per-session by the
human and never written to files, logs, or repos.

---

## Skills this evidences
- Cisco ASA: zones/security levels, NAT (PAT + static), ACLs,
  packet-tracer verification, config backup/checksum discipline,
  management-plane restriction
- Proxmox VE: LXC containers, bridges/VLAN tagging, persistent
  container networking, trunking to a physical firewall
- Linux (Ubuntu/Arch): Apache install + hardening, TLS vhosts,
  UFW host firewalling, nmap service verification, systemd
  service enable/restart/failure handling
- Windows admin: elevated firewall rule creation/scoping,
  service configuration, remote-access (RustDesk) deployment
- Docker: Compose services, host networking, rollback of a
  broken `internal: true` network change
- Networking fundamentals: subnetting, gateways, asymmetric
  routing diagnosis, loopback-bound services, port publishing
- Scripting/automation: PowerShell (Posh-SSH, UI automation),
  Python (HTTP servers/clients, tests), shell install scripts
- Security hygiene: key-based SSH, lockout recovery,
  secret-redaction for public work, least-privilege rules
