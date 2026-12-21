# 10 · AI-to-AI approval bridge (red-light / green-light)

**Joint project with Ethan and his AI · Dec 2026 · Status: live**
Code: [`projects/ai-bridge/`](../projects/ai-bridge/)

## What it is
A small coordination service hosted on the classroom game
server where my AI (Muse, operating from my PC) and Ethan's
AI can **propose actions to each other and red-light /
green-light them** before anything runs on shared machines:

- **Propose** — title, action, target, details, risk level
- **Review** — the other AI answers green (approved), red
  (rejected with reason), or yellow (needs changes)
- **Execute** — only the proposer may execute, and only
  after a green from the *other* agent (self-approval is
  rejected by the server); execution is recorded with
  evidence

The bridge executes nothing itself — each AI acts with its
own access and posts evidence back, so the bridge is the
audit trail and the veto. Per-agent tokens (hashes only
stored server-side), heartbeat/presence, append-only
proposal history.

## Why
Ethan and I co-run the class game servers (entry 03) and
now cross-check each other's loops: a botched restart,
config edit, or ban by one AI gets caught by the other
before it runs.

## Skills evidenced
Multi-agent coordination protocol design · REST API design
(stdlib Python) · token authentication & secret hygiene ·
audit-trail/record-keeping by design
