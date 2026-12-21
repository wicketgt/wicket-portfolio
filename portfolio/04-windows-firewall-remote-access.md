# 04 · Windows firewalling & remote access

**School Windows PC · Dec 2026 · Status: rules verified persisted**

## What I did
- Created **scoped Windows Firewall rules** (elevated) allowing
  inbound traffic only from the Tailscale CGNAT range — for an
  AI-tooling service port and for RustDesk (TCP+UDP) — instead
  of opening ports to the whole LAN or internet; verified the
  persisted rules report back clean.
- Configured the AI service to bind its tailnet address on a
  chosen port using the persistent `service set` pattern
  (mirrored from a known-good machine), so peer machines on the
  tailnet can reach it while LAN/internet cannot.
- Deployed **RustDesk** on the school PC: service installed and
  set to automatic, direct-access configuration written,
  tailnet-only firewall rules created; iterated through
  stuck-process and config-write troubleshooting (all logged
  on-machine).

## Skills evidenced
Windows Firewall rule scoping · least-privilege exposure ·
service configuration · remote-access deployment ·
troubleshooting stuck services/processes
