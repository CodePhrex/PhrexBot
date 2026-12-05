import unittest
from unittest.mock import patch
from ci_sentinel_gh_evidence import GhEvidence

class EvidenceBudgetTests(unittest.TestCase):
    def test_invalid_budget(self):
        for value in (0,201,True,-1):
            with self.assertRaises(ValueError):
                GhEvidence("gh",request_budget=value)
    def test_invalid_deadline(self):
        for value in (0,601,True,float("nan")):
            with self.assertRaises(ValueError):
                GhEvidence("gh",deadline_seconds=value)
    @patch("ci_sentinel_gh_evidence.subprocess.Popen")
    def test_exhausted_budget_blocks_process(self,popen):
        api=GhEvidence("gh",request_budget=1)
        api.requests_used=1
        self.assertTrue(api.exhausted())
        with self.assertRaises(ValueError):
            api.run("CodePhrex/PhrexBot",123)
        popen.assert_not_called()
    @patch("ci_sentinel_gh_evidence.subprocess.Popen")
    def test_expired_deadline_blocks_process(self,popen):
        api=GhEvidence("gh",deadline_seconds=1)
        api.deadline=0
        self.assertTrue(api.exhausted())
        with self.assertRaises(ValueError):
            api.run("CodePhrex/PhrexBot",123)
        popen.assert_not_called()
    @patch("ci_sentinel_gh_evidence.subprocess.Popen")
    def test_halted_blocks_process(self,popen):
        api=GhEvidence("gh",request_budget=5)
        api.halted=True
        with self.assertRaises(ValueError):
            api.run("CodePhrex/PhrexBot",123)
        popen.assert_not_called()
