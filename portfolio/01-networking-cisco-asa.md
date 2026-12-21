# 01 · Networking & Cisco ASA firewall — ForgeRange Tier 2/3

**Team project ("The Unauthorized Aliens"), Dec 2026 · Status: Tier 2
9/9 build tasks done (teacher sign-off pending at the time); Tier 3
web-box tasks completed, with an honest in-log correction (below).**

## What it is
A classroom network defended by a Cisco ASA (FPR-1010 class):
inside (office), DMZ, and outside zones plus a management
interface reachable only from trusted classroom networks.

## What I did
- Wrote the full policy as a rule sheet before changing anything:
  security levels, NAT (dynamic PAT egress + static NAT
  publishing the DMZ web server), and inbound ACLs —
  outside→DMZ web server HTTP/HTTPS only (SSH dropped),
  DMZ→inside denied except ICMP (DMZ host can reach the
  internet, cannot reach the office over TCP), management
  SSH/ASDM restricted to trusted networks, no telnet permits.
- Verified with ASA packet-tracer (allowed vs. dropped flows)
  plus real ping/curl tests.
- Captured BEFORE/AFTER running-config backups with matching
  checksums; the ASA template was deliberately left unchanged
  and the DMZ host was aligned to it instead (see
  [02 · Proxmox](02-proxmox-virtualization.md)).
- Tier 3: built the team company front page on the DMZ Apache
  server and hardened it — no version banner, no directory
  indexes (verified 403), no symlink following, path-walk test
  blocked (400), status module disabled, host firewall
  default-deny with SSH from the inside network only.
- Logged everything (PuTTY sessions + timestamped work log),
  including mistakes caught and corrected, and filed a
  correction unticking Tier 3 items that were only pre-existing
  template/Tier-2 evidence rather than freshly completed work.

## Skills evidenced
ASA zones/security levels · NAT · ACL design · packet-tracer ·
config backup/checksum discipline · management-plane restriction ·
Apache hardening · UFW · technical writing under a sign-off rubric

*Public copy: addresses, hostnames, and raw configs omitted on purpose.*
