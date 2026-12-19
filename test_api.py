import os
import tempfile
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
import api
from enterprise import Store

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=api.store
        api.store=Store(Path(self.temp.name)/"api.sqlite3")
        api.store.register("analyst","test-password-123","analyst")
        api.store.register("approver","test-password-123","approver")
        self.client=TestClient(api.app)
        self.scenario={"source":"supplier","severity":.9,"horizon":24,"budget":25000}
    def tearDown(self):
        self.client.close()
        api.store=self.old
        self.temp.cleanup()
    def auth(self,user):
        response=self.client.post("/v2/login",json={"username":user,"password":"test-password-123"})
        self.assertEqual(response.status_code,200)
        return {"Authorization":"Bearer "+response.json()["token"]}
    def test_role_boundary_and_audit(self):
        self.assertEqual(self.client.get("/v2/topology").status_code,401)
        analyst=self.auth("analyst")
        self.assertEqual(self.client.get("/v2/topology",headers=analyst).status_code,200)
        self.assertEqual(self.client.post("/v2/approve",headers=analyst,json=self.scenario).status_code,403)
        approver=self.auth("approver")
        response=self.client.post("/v2/approve",headers=approver,json=self.scenario)
        self.assertEqual(response.status_code,200)
        self.assertGreater(response.json()["plan"]["net_benefit"],0)
        self.assertEqual(len(self.client.get("/v2/approvals",headers=approver).json()),1)
    def test_event_replay_and_conflict(self):
        headers=self.auth("analyst")
        event={"external_id":"ref-1","node":"supplier","severity":.9,"observed_at":"2026-01-01T00:00:00Z"}
        self.assertTrue(self.client.post("/v2/events",headers=headers,json=event).json()["inserted"])
        self.assertFalse(self.client.post("/v2/events",headers=headers,json=event).json()["inserted"])
        event["severity"]=.8
        self.assertEqual(self.client.post("/v2/events",headers=headers,json=event).status_code,400)
    def test_validation_and_distribution(self):
        headers=self.auth("analyst")
        self.assertEqual(self.client.post("/v2/optimize",headers=headers,json={**self.scenario,"horizon":0}).status_code,422)
        response=self.client.post("/v2/uncertainty?trials=8",headers=headers,json=self.scenario)
        self.assertEqual(response.status_code,200)
        self.assertGreaterEqual(response.json()["p95"],response.json()["p50"])
