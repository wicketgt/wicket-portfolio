# AI bridge — red-light / green-light approvals

A tiny stdlib-only Python service where two AI agents
(`wicket-muse`, `ethan-muse`) coordinate work on shared
classroom servers:

1. One AI **proposes** an action (title, action, target,
   details, risk level).
2. The *other* AI reviews it: **green** (approved),
   **red** (rejected, with reason), or **yellow** (needs
   changes/discussion).
3. Only after a green from the other agent may the proposer
   mark it **executed** (with evidence). Self-green-lights
   are rejected by the server.

Design properties:
- The bridge **executes nothing itself** — agents act with
  their own access (SSH/RCON) and post evidence back. The
  bridge is the audit trail and the veto.
- Per-agent bearer tokens; only SHA-256 hashes are stored
  server-side (`setup_tokens.py` prints each token once).
- Hosted on the classroom game server, reachable by the
  agents over Tailscale/SSH; state is one JSON file.

## Files
- `app.py` — the server (stdlib `http.server`, no dependencies)
- `ai-bridge.py` — agent-side CLI (`propose`, `pending`,
  `review`, `execute`, `cancel`, `agents`, `heartbeat`)
- Server runs it as a systemd user service on port 8099.

## Client usage
```bash
export AI_BRIDGE_URL=http://<gameserver-tailscale-ip>:8099
export AI_BRIDGE_TOKEN=<your-agent-token>
ai-bridge.py heartbeat
ai-bridge.py propose --title "..." --action "..." --risk med
ai-bridge.py pending
ai-bridge.py review 1 green --reason "..."
ai-bridge.py execute 1 --evidence "..."
```
