#!/usr/bin/env python3
"""Client CLI for the AI red-light/green-light bridge.

Env: AI_BRIDGE_URL (default http://<gameserver-tailscale-ip>:8099),
AI_BRIDGE_TOKEN (your agent token, issued by the server admin).
Usage:
  ai-bridge.py heartbeat
  ai-bridge.py agents
  ai-bridge.py propose --title "..." --action "..." [--target X] [--details ...] [--risk low|med|high]
  ai-bridge.py pending | list
  ai-bridge.py show ID
  ai-bridge.py review ID green|red|yellow [--reason "..."]
  ai-bridge.py execute ID [--evidence "..."]
  ai-bridge.py cancel ID
"""
import argparse, json, os, sys, urllib.request, urllib.error

URL = os.environ.get("AI_BRIDGE_URL", "http://<gameserver-tailscale-ip>:8099").rstrip("/")
TOKEN = os.environ.get("AI_BRIDGE_TOKEN", "")

def call(method, path, body=None):
    req = urllib.request.Request(URL + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("heartbeat"); sub.add_parser("agents")
    p = sub.add_parser("propose")
    p.add_argument("--title", required=True); p.add_argument("--action", required=True)
    p.add_argument("--target", default=""); p.add_argument("--details", default=""); p.add_argument("--risk", default="med")
    sub.add_parser("pending"); sub.add_parser("list")
    s = sub.add_parser("show"); s.add_argument("id")
    r = sub.add_parser("review"); r.add_argument("id"); r.add_argument("verdict"); r.add_argument("--reason", default="")
    e = sub.add_parser("execute"); e.add_argument("id"); e.add_argument("--evidence", default="")
    c = sub.add_parser("cancel"); c.add_argument("id")
    a = ap.parse_args()
    if a.cmd == "heartbeat": code, out = call("POST", "/agents/heartbeat", {})
    elif a.cmd == "agents": code, out = call("GET", "/agents")
    elif a.cmd == "propose": code, out = call("POST", "/proposals", {"title": a.title, "action": a.action, "target": a.target, "details": a.details, "risk": a.risk})
    elif a.cmd == "pending": code, out = call("GET", "/proposals?status=pending")
    elif a.cmd == "list": code, out = call("GET", "/proposals?status=all")
    elif a.cmd == "show": code, out = call("GET", f"/proposals/{a.id}")
    elif a.cmd == "review": code, out = call("POST", f"/proposals/{a.id}/review", {"verdict": a.verdict, "reason": a.reason})
    elif a.cmd == "execute": code, out = call("POST", f"/proposals/{a.id}/execute", {"evidence": a.evidence})
    elif a.cmd == "cancel": code, out = call("POST", f"/proposals/{a.id}/cancel", {})
    print(f"HTTP {code}")
    print(json.dumps(out, indent=2))
    sys.exit(0 if code < 300 else 1)

if __name__ == "__main__":
    main()
