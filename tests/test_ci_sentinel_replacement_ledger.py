import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch, Mock
from ci_sentinel import IncidentStore
from ci_sentinel_replacement_ledger import ReplacementEvidence

class ReplacementLedgerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"incidents.db"
        IncidentStore(self.path)
        self.item=dict(repository="CodePhrex/PhrexBot",run_id=100,attempt=1,head_sha="a"*40)
        self.key=tuple(self.item.values())
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES(?,?,?,?,?,?)",(*self.key,"failure","2026-01-01"))
        self.ledger=ReplacementEvidence(self.path)
        self.api=Mock()
        self.mock=patch("ci_sentinel_replacement_ledger.verify_replacement")
        self.verify=self.mock.start()
        self.addCleanup(self.mock.stop)
        self.verify.return_value=dict(replacement_run_id=101,replacement_attempt=1,replacement_head_sha="b"*40,workflow_id=9,pr_number=7)

    def reconcile(self):
        return self.ledger.reconcile(self.item,self.api,101,"b"*40,["test"])

    def count(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT COUNT(*) FROM ci_replacement_evidence").fetchone()[0]

    def test_persistent_deduplicated_evidence(self):
        self.assertEqual(self.reconcile(),"recorded")
        self.ledger=ReplacementEvidence(self.path)
        self.assertEqual(self.reconcile(),"duplicate")
        self.assertEqual(self.count(),1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT replacement_run_id,replacement_attempt,replacement_head_sha,workflow_id,pr_number FROM ci_replacement_evidence").fetchone(),(101,1,"b"*40,9,7))
            self.assertEqual(db.execute("SELECT state,conclusion FROM ci_incidents").fetchone(),("pending","failure"))
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='ci_repair'").fetchone())

    def test_unverified_not_saved(self):
        self.verify.return_value=None
        self.assertEqual(self.reconcile(),"unverified")
        self.assertEqual(self.count(),0)

    def test_missing_incident(self):
        self.item["attempt"]=2
        self.assertEqual(self.reconcile(),"not_recorded")
        self.verify.assert_not_called()
        self.assertEqual(self.count(),0)

    def test_failed_recheck_preserves_history(self):
        self.assertEqual(self.reconcile(),"recorded")
        self.verify.return_value=None
        self.assertEqual(self.reconcile(),"unverified")
        self.assertEqual(self.count(),1)

    def test_distinct_replacement_attempt_preserved(self):
        self.assertEqual(self.reconcile(),"recorded")
        self.verify.return_value["replacement_attempt"]=2
        self.assertEqual(self.reconcile(),"recorded")
        self.assertEqual(self.count(),2)

if __name__=="__main__":
    unittest.main()
