#!/usr/bin/env python3
"""AI-to-AI red-light/green-light approval bridge (stdlib only).

Agents propose actions; the OTHER agent reviews green/red/yellow.
A proposal may be marked executed only by its proposer after a
green review from a different agent. This service executes nothing
itself - agents act with their own access and post evidence.
Tokens: tokens.json {agent: sha256hex(token)} mode 600, created by
setup_tokens.py (prints each token once).
"""
import hashlib, json, os, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

BASE = os.path.dirname(os.path.abspath(__file__))
TOKENS = os.path.join(BASE, "tokens.json")
STATE = os.path.join(BASE, "state.json")
PORT = int(os.environ.get("AI_BRIDGE_PORT", "8099"))
LOCK = threading.Lock()

def load_json(path, default):
    try: return json.load(open(path))
    except Exception: return default

def save_json(path, obj):
    tmp = path + ".tmp"
    json.dump(obj, open(tmp, "w"), indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)

def find_agent(token):
    if not token: return None
    h = hashlib.sha256(token.encode()).hexdigest()
    for name, rec in load_json(TOKENS, {}).items():
        if h == rec.get("hash"): return name
    return None

def load_state():
    return load_json(STATE, {"seq": 0, "proposals": [], "agents": {}})

class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"{self.client_address[0]} {fmt % args}", flush=True)

    def send_json(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def auth(self):
        hdr = self.headers.get("Authorization", "")
        token = hdr[7:] if hdr.startswith("Bearer ") else ""
        return find_agent(token)

    def body(self):
        ln = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(ln).decode(errors="replace") if ln else "{}"
        try: return json.loads(raw or "{}")
        except Exception: return {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            st = load_state()
            return self.send_json({"ok": True, "agents": st["agents"], "proposals": len(st["proposals"])})
        agent = self.auth()
        if not agent: return self.send_json({"error": "unauthorized"}, 401)
        parts = [p for p in path.split("/") if p]
        with LOCK:
            st = load_state()
            if parts == ["agents"]:
                return self.send_json({"agents": st["agents"]})
            if parts == ["proposals"]:
                q = parse_qs(urlparse(self.path).query)
                want = q.get("status", ["all"])[0]
                items = st["proposals"] if want == "all" else [p for p in st["proposals"] if p["status"] == want]
                return self.send_json({"proposals": items})
            if len(parts) == 2 and parts[0] == "proposals":
                for p in st["proposals"]:
                    if str(p["id"]) == parts[1]: return self.send_json(p)
                return self.send_json({"error": "not found"}, 404)
        return self.send_json({"error": "bad path"}, 404)

    def do_POST(self):
        agent = self.auth()
        if not agent: return self.send_json({"error": "unauthorized"}, 401)
        parts = [p for p in urlparse(self.path).path.split("/") if p]
        b = self.body()
        with LOCK:
            st = load_state()
            st["agents"][agent] = int(time.time())
            if parts == ["agents", "heartbeat"]:
                save_json(STATE, st)
                return self.send_json({"ok": True, "agent": agent, "ts": st["agents"][agent]})
            if parts == ["proposals"]:
                title = str(b.get("title", "")).strip()[:200]
                action = str(b.get("action", "")).strip()[:2000]
                if not title or not action:
                    return self.send_json({"error": "title and action required"}, 400)
                st["seq"] += 1
                p = {
                    "id": st["seq"], "proposer": agent, "title": title,
                    "action": action, "target": str(b.get("target", ""))[:200],
                    "details": str(b.get("details", ""))[:4000],
                    "risk": str(b.get("risk", "med"))[:20],
                    "status": "pending", "created": int(time.time()),
                    "reviews": [], "executed": None,
                }
                st["proposals"].append(p)
                save_json(STATE, st)
                return self.send_json(p, 201)
            if len(parts) == 3 and parts[0] == "proposals":
                pid, verb = parts[1], parts[2]
                prop = next((p for p in st["proposals"] if str(p["id"]) == pid), None)
                if not prop: return self.send_json({"error": "not found"}, 404)
                if verb == "review":
                    verdict = str(b.get("verdict", "")).lower()
                    if verdict not in ("green", "red", "yellow"):
                        return self.send_json({"error": "verdict must be green|red|yellow"}, 400)
                    if agent == prop["proposer"] and verdict == "green":
                        return self.send_json({"error": "proposer cannot green-light own proposal"}, 403)
                    prop["reviews"].append({"by": agent, "verdict": verdict,
                                            "reason": str(b.get("reason", ""))[:1000], "ts": int(time.time())})
                    if verdict == "green" and agent != prop["proposer"]:
                        prop["status"] = "approved"
                    elif verdict == "red":
                        prop["status"] = "rejected"
                    save_json(STATE, st)
                    return self.send_json(prop)
                if verb == "execute":
                    if agent != prop["proposer"]:
                        return self.send_json({"error": "only proposer executes"}, 403)
                    greens = [r for r in prop["reviews"] if r["verdict"] == "green" and r["by"] != prop["proposer"]]
                    if not greens:
                        return self.send_json({"error": "no green light from the other AI yet"}, 409)
                    if prop["status"] == "rejected":
                        return self.send_json({"error": "proposal was rejected"}, 409)
                    prop["status"] = "executed"
                    prop["executed"] = {"by": agent, "evidence": str(b.get("evidence", ""))[:2000], "ts": int(time.time())}
                    save_json(STATE, st)
                    return self.send_json(prop)
                if verb == "cancel":
                    if agent != prop["proposer"]:
                        return self.send_json({"error": "only proposer can cancel"}, 403)
                    prop["status"] = "cancelled"
                    save_json(STATE, st)
                    return self.send_json(prop)
        return self.send_json({"error": "bad path"}, 404)

if __name__ == "__main__":
    print(f"AI bridge on :{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
