"""Local HTTP service with a simulation and an approval audit log."""
import json
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
from datetime import datetime, timezone
from cascade import demo

ROOT = Path(__file__).parent
GRAPH = demo()
DB = ROOT / "audit.sqlite3"

class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/api/graph":
            self.send_json({"nodes":[asdict(n) for n in GRAPH.nodes.values()],"edges":[asdict(e) for e in GRAPH.edges]})
        elif self.path == "/api/audit":
            with sqlite3.connect(DB) as db:
                self.send_json([{"time":r[0],"source":r[1],"target":r[2],"decision":r[3]} for r in db.execute("SELECT time,source,target,decision FROM audit ORDER BY rowid DESC LIMIT 100")])
        elif self.path == "/":
            payload = (ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        else:
            self.send_json({"error":"Not found"},404)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length",0))
            if not 0 < length <= 10000:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(length))
            source = data["source"]
            severity = float(data["severity"])
            horizon = int(data["horizon"])
            budget = float(data.get("budget",25000))
            if not 0 <= budget <= 1000000:
                raise ValueError("Invalid budget")
            result = GRAPH.simulate(source,severity,horizon)
            options = GRAPH.plan(source,severity,horizon,budget)
            if self.path == "/api/simulate":
                self.send_json({"result":result,"options":options})
            elif self.path == "/api/approve":
                target = data["target"]
                option = next((o for o in options if o["id"] == target and o["net_benefit"] > 0),None)
                if not option:
                    raise ValueError("No eligible intervention")
                with sqlite3.connect(DB) as db:
                    db.execute("INSERT INTO audit VALUES (?,?,?,?)",(datetime.now(timezone.utc).isoformat(),source,target,"approved simulation"))
                self.send_json({"result":GRAPH.simulate(source,severity,horizon,{target:.75}),"option":option})
            else:
                self.send_json({"error":"Not found"},404)
        except (ValueError, KeyError, TypeError, OverflowError) as exc:
            self.send_json({"error":str(exc)},400)

if __name__ == "__main__":
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS audit(time TEXT,source TEXT,target TEXT,decision TEXT)")
    print("Cascade AI at http://127.0.0.1:8765")
    ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
