import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock
from ci_sentinel import IncidentStore
from ci_sentinel_history import HistoricalEvidence, observe

class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"incidents.db"
        IncidentStore(self.path)
        self.item=dict(repository="CodePhrex/PhrexBot",run_id=123,attempt=1,head_sha="a"*40)
        self.key=tuple(self.item.values())
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES(?,?,?,?,?,?)",(*self.key,"failure","2026-01-01"))
        self.api=Mock()
        self.run=dict(id=123,repository={"full_name":self.item["repository"]},
                      head_repository={"full_name":self.item["repository"]},
                      head_sha=self.item["head_sha"],run_attempt=1,status="completed",conclusion="failure")
        self.api.run.return_value=self.run
        self.history=HistoricalEvidence(self.path)

    def test_current_failure(self):
        self.assertEqual(observe(self.item,self.api),("failure_observed",1))

    def test_successful_retry_no_repair_attribution(self):
        self.run.update(run_attempt=2,conclusion="success")
        self.assertEqual(self.history.reconcile(self.item,self.api),"newer_attempt_succeeded")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT observation,observed_attempt FROM ci_historical_evidence").fetchone(),("newer_attempt_succeeded",2))
            self.assertEqual(db.execute("SELECT state,conclusion FROM ci_incidents").fetchone(),("pending","failure"))
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='ci_repair'").fetchone())

    def test_superseded_not_success(self):
        self.run.update(run_attempt=2,status="in_progress",conclusion=None)
        self.assertEqual(observe(self.item,self.api),("superseded_attempt",2))

    def test_mismatch_and_transport_failure(self):
        self.run["head_sha"]="b"*40
        self.assertEqual(observe(self.item,self.api),("unverified",None))
        self.api.run.side_effect=RuntimeError("private diagnostic")
        self.assertEqual(observe(self.item,self.api),("unverified",None))

    def test_unrecorded_incident(self):
        self.item["run_id"]=999
        self.assertEqual(self.history.reconcile(self.item,self.api),"not_recorded")
        self.api.run.assert_not_called()

    def test_does_not_erase_verified_observation_on_transport_failure(self):
        self.run.update(run_attempt=2,conclusion="success")
        self.history.reconcile(self.item,self.api)
        self.api.run.side_effect=RuntimeError("unavailable")
        self.history.reconcile(self.item,self.api)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT observation,observed_attempt FROM ci_historical_evidence").fetchone(),("newer_attempt_succeeded",2))

if __name__=="__main__":
    unittest.main()
