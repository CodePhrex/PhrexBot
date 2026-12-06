import unittest
from queue import Queue
from types import SimpleNamespace
from standalone_session_status import status_rows, readiness_role, verification_worker

class ReadinessPanelTests(unittest.TestCase):
    def test_roles(self):
        self.assertEqual(readiness_role(True,"last report succeeded"),"SUCCESS")
        self.assertEqual(readiness_role(True,"last report denied"),"ERROR")
        self.assertEqual(readiness_role(True,"unverified"),"WARNING")
        self.assertEqual(readiness_role(False,"disabled"),"SYSTEM")
    def test_panel(self):
        rows=status_rows(True,"last report denied",True,"Windows service state: running","inventory verified","manual entry")
        self.assertIn(("ERROR","Project gateway: last report denied"),rows)
        self.assertIn(("SUCCESS","Windows service state: running"),rows)
        self.assertTrue(any("inference not verified" in line for _,line in rows))
    def test_local_probe(self):
        q=Queue()
        verification_worker(None,q,SimpleNamespace(model_available=lambda:True))
        self.assertEqual(q.get_nowait(),("model_verification","inventory verified"))
        self.assertEqual(q.get_nowait()[1].status,"unavailable")
    def test_probe_exception(self):
        q=Queue()
        def fail(): raise RuntimeError("secret")
        verification_worker(None,q,SimpleNamespace(model_available=fail))
        self.assertEqual(q.get_nowait(),("model_verification","inventory unavailable"))
