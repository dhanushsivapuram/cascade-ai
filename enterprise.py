"""Persistent operational topology, events, forecast, and governed mitigation."""
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import json
import secrets
import hashlib
import sqlite3
from contextlib import contextmanager
import math
import random
from concurrent.futures import ProcessPoolExecutor
from cascade import Graph, Node, Edge, demo

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes(id TEXT PRIMARY KEY,name TEXT NOT NULL,department TEXT NOT NULL,loss REAL NOT NULL);
CREATE TABLE IF NOT EXISTS edges(source TEXT REFERENCES nodes(id),target TEXT REFERENCES nodes(id),weight REAL NOT NULL,delay INTEGER NOT NULL,PRIMARY KEY(source,target));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,external_id TEXT UNIQUE NOT NULL,node TEXT REFERENCES nodes(id),severity REAL NOT NULL,observed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY,role TEXT NOT NULL,salt TEXT NOT NULL,digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,username TEXT REFERENCES users(username),expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY,created_at TEXT NOT NULL,username TEXT NOT NULL,scenario TEXT NOT NULL,plan TEXT NOT NULL);
"""

def now():
    return datetime.now(timezone.utc).isoformat()

def password_digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),200000).hex()

class Store:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.executescript(SCHEMA)
            if not db.execute("SELECT 1 FROM nodes LIMIT 1").fetchone():
                graph=demo()
                db.executemany("INSERT INTO nodes VALUES(?,?,?,?)",[(n.id,n.name,n.department,n.loss_per_hour) for n in graph.nodes.values()])
                db.executemany("INSERT INTO edges VALUES(?,?,?,?)",[(e.source,e.target,e.weight,e.delay) for e in graph.edges])

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")
        try:
            with db:
                yield db
        finally:
            db.close()

    def graph(self):
        with self.connect() as db:
            return Graph([Node(*r) for r in db.execute("SELECT * FROM nodes")],[Edge(*r) for r in db.execute("SELECT * FROM edges")])

    def register(self, username, password, role):
        if role not in ("analyst","approver") or len(password)<12 or not username:
            raise ValueError("Invalid account")
        salt=secrets.token_hex(16)
        with self.connect() as db:
            db.execute("INSERT INTO users VALUES(?,?,?,?)",(username,role,salt,password_digest(password,salt)))

    def authenticate(self, username, password):
        with self.connect() as db:
            row=db.execute("SELECT * FROM users WHERE username=?",(username,)).fetchone()
            if row is None or not secrets.compare_digest(row["digest"],password_digest(password,row["salt"])):
                raise PermissionError("Invalid credentials")
            token=secrets.token_urlsafe(32)
            db.execute("INSERT INTO sessions VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),username,datetime.now(timezone.utc).timestamp()+3600))
            return token

    def identity(self, token, approver=False):
        with self.connect() as db:
            row=db.execute("SELECT u.username,u.role FROM sessions s JOIN users u ON s.username=u.username WHERE token=? AND expires>?",(hashlib.sha256(token.encode()).hexdigest(),datetime.now(timezone.utc).timestamp())).fetchone()
        if row is None or (approver and row["role"]!="approver"):
            raise PermissionError("Insufficient authorization")
        return dict(row)

    def ingest(self, external_id, node, severity, observed_at):
        if not external_id or not 0<=severity<=1:
            raise ValueError("Invalid event")
        timestamp=datetime.fromisoformat(observed_at.replace("Z","+00:00"))
        if timestamp.tzinfo is None:
            raise ValueError("Timestamp must include a time zone")
        timestamp=timestamp.astimezone(timezone.utc).isoformat()
        with self.connect() as db:
            cursor=db.execute("INSERT INTO events(external_id,node,severity,observed_at) VALUES(?,?,?,?) ON CONFLICT(external_id) DO NOTHING",(external_id,node,severity,timestamp))
            if cursor.rowcount:
                return True
            existing=db.execute("SELECT node,severity,observed_at FROM events WHERE external_id=?",(external_id,)).fetchone()
            if tuple(existing)!=(node,severity,timestamp):
                raise ValueError("Conflicting duplicate event")
            return False

    def recent(self,node,limit=100):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM events WHERE node=? ORDER BY observed_at DESC,id DESC LIMIT ?",(node,limit))]

    def record(self,username,scenario,plan):
        with self.connect() as db:
            return db.execute("INSERT INTO approvals(created_at,username,scenario,plan) VALUES(?,?,?,?)",(now(),username,json.dumps(scenario),json.dumps(plan))).lastrowid

    def approvals(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM approvals ORDER BY id DESC LIMIT 100")]

def optimize(graph, source, severity, horizon, budget, max_actions=3):
    """Greedy marginal net benefit under a shared budget, with recomputed interactions."""
    baseline=graph.simulate(source,severity,horizon)
    chosen={}
    spent=0
    actions=[]
    current=baseline["loss"]
    candidates={r["id"] for r in baseline["affected"] if r["id"]!=source}
    for _ in range(max_actions):
        best=None
        for identifier in sorted(candidates):
            cost=max(500,graph.nodes[identifier].loss_per_hour*2)
            if spent+cost>budget:
                continue
            loss=graph.simulate(source,severity,horizon,{**chosen,identifier:.75})["loss"]
            net=current-loss-cost
            if net>0 and (best is None or net>best[0]):
                best=(net,identifier,cost,loss)
        if best is None:
            break
        net,identifier,cost,loss=best
        chosen[identifier]=.75
        candidates.remove(identifier)
        spent+=cost
        actions.append({"node":identifier,"cost":cost,"marginal_net":round(net,2)})
        current=loss
    return {"baseline":baseline["loss"],"remaining":current,"cost":spent,"net_benefit":round(baseline["loss"]-current-spent,2),"actions":actions}

def _trial(args):
    graph,source,severity,horizon,seed,mitigation=args
    rng=random.Random(seed)
    edges=[Edge(e.source,e.target,e.weight*rng.uniform(.7,1),e.delay+rng.randrange(2)) for e in graph.edges]
    perturbed=Graph(list(graph.nodes.values()),edges)
    return perturbed.simulate(source,severity,horizon,mitigation)["loss"]

def uncertainty(graph,source,severity,horizon,trials=100,workers=2,seed=42,mitigation=None):
    if not 1<=trials<=1000 or not 1<=workers<=8:
        raise ValueError("Invalid simulation settings")
    tasks=((graph,source,severity,horizon,seed+i,mitigation) for i in range(trials))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        losses=sorted(pool.map(_trial,tasks,chunksize=max(1,trials//(workers*4))))
    return {"trials":trials,"mean":round(sum(losses)/trials,2),"p50":losses[(trials-1)//2],"p95":losses[math.ceil(.95*trials)-1],"max":losses[-1]}
