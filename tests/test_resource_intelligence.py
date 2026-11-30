import unittest
from unittest.mock import Mock, patch
from resource_intelligence import Monitor, verified, start_resource_monitor

class ResourceTests(unittest.TestCase):
    def test_sustained_cooldown_recovery(self):
        m = Monitor()
        for t in (0,60): self.assertEqual(m.observe({"Memory":96},t), [])
        self.assertEqual(m.observe({"Memory":96},120), [("Memory","critical",96)])
        m.consume("Memory","critical",120)
        self.assertEqual(m.observe({"Memory":96},180), [])
        self.assertTrue(m.observe({"Memory":96},1920))
        for t in (1980,2040): self.assertEqual(m.observe({"Memory":70},t), [])
        self.assertEqual(m.observe({"Memory":70},2100), [("Memory","normal",70)])
    def test_invalid_breaks_streak(self):
        m=Monitor(); m.observe({"CPU":99},0); m.observe({"CPU":99},60); m.observe({"CPU":float("nan")},120)
        self.assertEqual(m.observe({"CPU":99},180), [])
    def test_destination(self):
        c=Mock(); c.auth_test.return_value={"team_id":"T1"}; channel="C123456789"
        info=dict(id=channel,is_private=True,is_member=True,is_shared=False,is_ext_shared=False,is_archived=False)
        c.conversations_info.return_value={"channel":info}
        self.assertTrue(verified(c,"T1",channel)); info["is_shared"]=True
        self.assertFalse(verified(c,"T1",channel)); self.assertFalse(verified(c,"T2",channel))
    @patch.dict("os.environ", {"PHREX_RESOURCE_ALERT_CHANNEL":""})
    def test_disabled(self):
        c=Mock(); start_resource_monitor(c,"T1",Mock()); c.assert_not_called()
