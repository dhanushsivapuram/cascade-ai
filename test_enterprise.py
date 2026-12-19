import tempfile
import unittest
from pathlib import Path
from enterprise import Store,optimize,uncertainty
from cascade import demo

class EnterpriseTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.directory.name)/"test.sqlite3")
    def tearDown(self):
        self.directory.cleanup()
    def test_persistent_topology(self):
        self.assertEqual(len(self.store.graph().nodes),10)
    def test_idempotent_ingestion(self):
        event=("event-1","supplier",.7,"2026-01-01T00:00:00+00:00")
        self.assertTrue(self.store.ingest(*event))
        self.assertFalse(self.store.ingest(*event))
        self.assertEqual(len(self.store.recent("supplier")),1)
        with self.assertRaises(ValueError):
            self.store.ingest("event-1","supplier",.8,event[3])
    def test_identity_and_permission(self):
        self.store.register("a","test-password-123","analyst")
        token=self.store.authenticate("a","test-password-123")
        self.assertEqual(self.store.identity(token)["role"],"analyst")
        with self.assertRaises(PermissionError): self.store.identity(token,True)
        with self.assertRaises(PermissionError): self.store.authenticate("a","wrong")
    def test_approval(self):
        self.store.record("test",{"source":"supplier"},{"cost":100})
        self.assertEqual(len(self.store.approvals()),1)
    def test_optimization(self):
        result=optimize(demo(),"supplier",.9,24,25000)
        self.assertLessEqual(result["cost"],25000)
        self.assertGreater(result["net_benefit"],0)
        self.assertLess(result["remaining"],result["baseline"])
        self.assertEqual(len(set(a["node"] for a in result["actions"])),len(result["actions"]))
    def test_reproducible_uncertainty(self):
        self.assertEqual(uncertainty(demo(),"supplier",.9,24,8,1),uncertainty(demo(),"supplier",.9,24,8,2))

if __name__=="__main__": unittest.main()
