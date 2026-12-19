"""Authenticated FastAPI service exposing the enterprise simulation stack."""
import os
from pathlib import Path
from dataclasses import asdict
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from enterprise import Store, optimize, uncertainty

store=Store(os.environ.get("CASCADE_DB",str(Path(__file__).with_name("enterprise.sqlite3"))))
app=FastAPI(title="Cascade AI Enterprise API",version="2.0.0")

class Login(BaseModel):
    username:str
    password:str

class Event(BaseModel):
    external_id:str
    node:str
    severity:float=Field(ge=0,le=1)
    observed_at:str

class Scenario(BaseModel):
    source:str
    severity:float=Field(ge=0,le=1)
    horizon:int=Field(ge=1,le=168)
    budget:float=Field(ge=0,le=1000000)

def identity(authorization,approver=False):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401,"Bearer token required")
    try:
        return store.identity(authorization[7:],approver)
    except PermissionError:
        raise HTTPException(403,"Access denied")

@app.get("/health")
def health():
    return {"status":"ok"}

@app.post("/v2/login")
def login(data:Login):
    try:
        return {"token":store.authenticate(data.username,data.password)}
    except PermissionError:
        raise HTTPException(401,"Invalid credentials")

@app.get("/v2/topology")
def topology(authorization:str|None=Header(None)):
    identity(authorization)
    graph=store.graph()
    return {"nodes":[asdict(n) for n in graph.nodes.values()],"edges":[asdict(e) for e in graph.edges]}

@app.post("/v2/events")
def ingest(data:Event,authorization:str|None=Header(None)):
    identity(authorization)
    try:
        if data.node not in store.graph().nodes:
            raise ValueError("Unknown node")
        return {"inserted":store.ingest(**data.model_dump())}
    except ValueError as exc:
        raise HTTPException(400,str(exc))

@app.get("/v2/events/{node}")
def events(node:str,authorization:str|None=Header(None)):
    identity(authorization)
    return store.recent(node)

@app.post("/v2/optimize")
def plan(data:Scenario,authorization:str|None=Header(None)):
    identity(authorization)
    try:
        return optimize(store.graph(),**data.model_dump())
    except ValueError as exc:
        raise HTTPException(400,str(exc))

@app.post("/v2/uncertainty")
def distribution(data:Scenario,trials:int=100,authorization:str|None=Header(None)):
    identity(authorization)
    try:
        if data.source not in store.graph().nodes:
            raise ValueError("Unknown node")
        graph=store.graph()
        return uncertainty(graph,data.source,data.severity,data.horizon,trials=trials)
    except ValueError as exc:
        raise HTTPException(400,str(exc))

@app.post("/v2/approve")
def approve(data:Scenario,authorization:str|None=Header(None)):
    user=identity(authorization,True)
    result=plan(data,authorization)
    if not result["actions"]:
        raise HTTPException(409,"No beneficial actions")
    return {"approval_id":store.record(user["username"],data.model_dump(),result),"plan":result}

@app.get("/v2/approvals")
def approvals(authorization:str|None=Header(None)):
    identity(authorization,True)
    return store.approvals()
