import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock, patch
from ci_sentinel import IncidentStore
from ci_sentinel_discovery_worker import cycle

class DiscoveryWorkerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"incidents.db"
        IncidentStore(self.path)
        self.repo="CodePhrex/PhrexBot"
        self.policy={(self.repo,9):["test"]}
        self.api=Mock()
        self.api.run.return_value={"workflow_id":9}
        with closing(sqlite3.connect(self.path)) as db,db:
            for rid in (100,101,102):
                db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES(?,?,?,?,?,?)",
                           (self.repo,rid,1,"a"*40,"failure","2026-01-01"))

    @patch("ci_sentinel_discovery_worker.discover")
    def test_missing_policy_skips(self,discover):
        result=cycle(self.path,self.api,{})
        self.assertEqual(result["skipped"],3)
        discover.assert_not_called()

    @patch("ci_sentinel_discovery_worker.discover",return_value=[])
    def test_cursor(self,discover):
        first=cycle(self.path,self.api,self.policy,limit=2)
        self.assertEqual(first["scanned"],2)
        self.assertEqual(first["unverified"],2)
        second=cycle(self.path,self.api,self.policy,after=first["next_cursor"],limit=2)
        self.assertEqual(second["scanned"],1)
        self.assertEqual(second["next_cursor"],0)

    @patch("ci_sentinel_replacement_ledger.verify_replacement")
    @patch("ci_sentinel_discovery_worker.discover")
    def test_policy_passed_to_independent_verifier(self,discover,ledger):
        discover.return_value=[dict(run_id=200,expected_sha="b"*40)]
        ledger.return_value=dict(replacement_run_id=200,replacement_attempt=1,replacement_head_sha="b"*40,workflow_id=9,pr_number=7)
        result=cycle(self.path,self.api,self.policy,limit=1)
        self.assertEqual(result["recorded"],1)
        self.assertEqual(ledger.call_args.args[-1],["test"])

    @patch("ci_sentinel_replacement_ledger.verify_replacement")
    @patch("ci_sentinel_discovery_worker.discover")
    def test_candidate_bound(self,discover,ledger):
        discover.return_value=[dict(run_id=i,expected_sha="b"*40) for i in range(200,205)]
        ledger.return_value=None
        result=cycle(self.path,self.api,self.policy,limit=1)
        self.assertEqual(ledger.call_count,2)
        self.assertEqual(result["unverified"],1)

    def test_api_failure(self):
        self.api.run.side_effect=RuntimeError("unavailable")
        self.assertEqual(cycle(self.path,self.api,self.policy)["errors"],3)

    def test_invalid_bounds(self):
        with self.assertRaises(ValueError):
            cycle(self.path,self.api,self.policy,limit=11)

    def test_budget_exhausted_before_cycle(self):
        self.api.exhausted.return_value=True
        result=cycle(self.path,self.api,self.policy,after=0)
        self.assertTrue(result["budget_exhausted"])
        self.assertEqual(result["scanned"],0)
        self.assertEqual(result["next_cursor"],0)
        self.api.run.assert_not_called()
