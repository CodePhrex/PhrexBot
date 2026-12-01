import unittest
from unittest.mock import patch
from ci_sentinel_repair_worker import cycle

R="CodePhrex/PhrexBot"
class WorkerTests(unittest.TestCase):
    def invoke(self,**kwargs):
        return cycle("fixture.db",object(),{R:"fixture-clone"},"fixture-root","codex.exe","git.exe",{R},**kwargs)
    @patch("ci_sentinel_repair_worker.RepairQueue")
    def test_disabled_default(self,queue):
        self.assertEqual(self.invoke(),"disabled")
        queue.assert_not_called()
    @patch("ci_sentinel_repair_worker.RepairQueue")
    def test_sandbox_gate(self,queue):
        self.assertEqual(self.invoke(enabled=True),"disabled")
        queue.assert_not_called()
    @patch("ci_sentinel_repair_worker.RepairQueue")
    @patch("ci_sentinel_repair_worker.prepare")
    def test_scoped_dispatch(self,prepare,queue):
        def dispatch(api,authorize,send,scope):
            self.assertEqual(scope,{R})
            evidence={"repository":R,"failed_jobs":[{"classification":"test_failure"}]}
            self.assertTrue(authorize(evidence))
            self.assertFalse(authorize(dict(evidence,repository="Other/Repo")))
            self.assertFalse(authorize(dict(evidence,failed_jobs=[{"classification":"unknown"}])))
            return send(evidence,"fixture-key")
        queue.return_value.dispatch_one.side_effect=dispatch
        prepare.return_value={"status":"accepted"}
        self.assertEqual(self.invoke(enabled=True,sandbox_accepted=True),{"status":"accepted"})
        prepare.assert_called_once()
    @patch("ci_sentinel_repair_worker.RepairQueue")
    def test_empty_scope(self,queue):
        self.assertEqual(cycle("fixture.db",object(),{R:"clone"},"root","codex.exe","git.exe",set(),enabled=True,sandbox_accepted=True),"disabled")
        queue.assert_not_called()

if __name__=="__main__":
    unittest.main()
