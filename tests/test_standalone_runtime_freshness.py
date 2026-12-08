import unittest
from standalone_runtime_freshness import RuntimeObservation

class RuntimeObservationTests(unittest.TestCase):
    def test_fresh_and_stale(self):
        now=[100]
        obs=RuntimeObservation(enabled=True,clock=lambda:now[0])
        self.assertEqual(obs.label(),"not checked")
        obs.record("ok")
        self.assertIn("current credential validity unverified",obs.label())
        now[0]=400
        self.assertIn("stale",obs.label())

    def test_denial_replaces_success(self):
        obs=RuntimeObservation(enabled=True,clock=lambda:100)
        obs.record("ok")
        obs.record("denied")
        self.assertIn("access denied",obs.label())
        self.assertNotIn("last snapshot received",obs.label())

    def test_disabled(self):
        obs=RuntimeObservation(enabled=False)
        obs.record("ok")
        self.assertEqual(obs.label(),"disabled")

    def test_unexpected_status(self):
        obs=RuntimeObservation(enabled=True,clock=lambda:100)
        obs.record("unexpected")
        self.assertIn("unavailable",obs.label())
