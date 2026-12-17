import unittest
from standalone_session_status import ready_label, project_state, session_status

class SessionStatusTests(unittest.TestCase):
    def test_local(self):
        self.assertEqual(ready_label(False,"disabled"),"READY | Local session")
    def test_connected_unverified(self):
        self.assertIn("unverified",ready_label(True,"unverified"))
    def test_result_states(self):
        self.assertEqual(project_state("ok"),"last report succeeded")
        self.assertEqual(project_state("denied"),"last report denied")
        self.assertEqual(project_state("unavailable"),"unverified")
    def test_capabilities(self):
        text=session_status(True,"unverified",True,"Windows service state: running")
        self.assertIn("Project gateway: unverified",text)
        self.assertIn("plaintext",text)
        self.assertIn("Sentinel: production readiness not verified",text)
        self.assertIn("Windows service state: running",text)
        self.assertGreater(len(text.splitlines()),5)
