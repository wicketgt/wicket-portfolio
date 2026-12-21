# 02 · Proxmox VE virtualization

**Classroom Proxmox VE host · Dec 2026 · Status: in production for
the ForgeRange labs**

## What it is
The DMZ web server for the firewall labs runs as an Ubuntu LXC
container on a Proxmox VE host, on a VLAN-tagged bridge trunked
to the Cisco ASA (inside / DMZ / outside tags).

## What I did
- Inspected the host/container state and started the stopped
  DMZ container to test firewall rules against it.
- Diagnosed an addressing mismatch: the container's IP didn't
  match the address the ASA's DMZ-web object expected
  (firewall ping 0/5).
- Fix sequence: add the correct address live → verify
  (ping 5/5, HTTP 200) → make it persistent in the container's
  Proxmox network configuration → reboot the container →
  re-verify (single correct address, service enabled at boot).
- Enabled HTTPS on the container (ssl module + default-SSL
  site) and ran nmap self-scans proving loopback-only binding
  for mail/DNS and correct external exposure.
- Caught a misclicked "Remove" in a Proxmox network dialog
  (cancelled the confirmation, verified nothing was removed)
  and a wrong-window typing error (re-ran after focusing the
  correct console) — both logged, neither caused a change.

## Proxmox cluster building (Nov 2026)
- Mapped which cluster node names were already taken and
  which were free, and planned the next nodes to add.
- Joined additional Proxmox nodes into the existing
  multi-node cluster (cluster-join workflow end to end:
  join information, credentials entered on the joining
  node, link resolved by node hostname).
- Verified in the cluster dashboard afterwards: the full
  node set online with VMs/LXCs reporting normally.
  (Node names, addresses, fingerprints, and join secrets
  from those posts are omitted here on purpose.)
- Also planned the next expansion batch in a pinned post:
  which numbers/names are taken vs. free, and where the
  next nodes' numbering starts — documented before
  building, not invented on the fly.

## Skills evidenced
Proxmox VE clustering · node joins · LXC containers ·
bridges & VLAN tagging · 802.1Q
trunking to a physical firewall · persistent container
networking · reboot-persistence verification · nmap/TLS checks
