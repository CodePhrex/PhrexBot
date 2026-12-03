import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path
from ci_sentinel import IncidentStore
from ci_sentinel_outbox import SlackOutbox
from ci_sentinel_repair import RepairQueue
from ci_sentinel_dashboard import snapshot
from ci_sentinel_validation import ValidationLedger

class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"incidents.db"
        IncidentStore(self.path)
        self.key=("CodePhrex/PhrexDNA",123,1,"a"*40)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES (?,?,?,?,?,?)",(*self.key,"failure","2026-01-01"))

    def test_missing_optional_tables(self):
        row=snapshot(self.path)["incidents"][0]
        self.assertIsNone(row["r_state"])
        self.assertIsNone(row["s_state"])
        self.assertIsNone(row["review_state"])
        self.assertIsNone(row["regression_state"])
        self.assertIsNone(row["decision_reason"])
        self.assertIsNone(row["failure_classification"])
        self.assertIsNone(row["historical_observation"])
        self.assertIsNone(row["historical_attempt"])
        self.assertIsNone(row["replacement_evidence"])

    def test_joined_state_excludes_receipts(self):
        outbox=SlackOutbox(self.path)
        outbox.dispatch_one(lambda channel,text:{"ok":True,"channel":channel,"ts":"secret-receipt"})
        repair=RepairQueue(self.path)
        item=repair.claim({"CodePhrex/PhrexDNA"})
        repair.finish(item,"dispatched","private-receipt")
        data=snapshot(self.path)
        row=data["incidents"][0]
        self.assertEqual(row["r_state"],"dispatched")
        self.assertEqual(row["s_state"],"sent")
        self.assertNotIn("receipt",str(data))
        self.assertTrue(data["read_only"])

    def test_validation_state_sanitized(self):
        ValidationLedger(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_candidate_validation VALUES(?,?,?,?,?,?,?,?,?)",
                       (*self.key,"a"*64,1,"review_required",1.0,"passed"))
        data=snapshot(self.path)
        row=data["incidents"][0]
        self.assertEqual(row["review_state"],"review_required")
        self.assertEqual(row["regression_state"],"passed")
        self.assertNotIn("patch_sha256",row)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE ci_candidate_validation SET disposition='quarantined'")
        row=snapshot(self.path)["incidents"][0]
        self.assertEqual(row["review_state"],"quarantined")
        self.assertEqual(row["regression_state"],"unverified")

    def test_recorded_decision_details(self):
        RepairQueue(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state,decision_reason,failure_classification) VALUES(?,?,?,?,'blocked',?,?)",
                       (*self.key,"authorization_denied","test_failure"))
        row=snapshot(self.path)["incidents"][0]
        self.assertEqual(row["decision_reason"],"Repair authorization denied")
        self.assertEqual(row["failure_classification"],"Test failure")
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE ci_repair SET decision_reason='SECRET_RAW_LOG',failure_classification='SECRET_RAW_LOG'")
        row=snapshot(self.path)["incidents"][0]
        self.assertIsNone(row["decision_reason"])
        self.assertIsNone(row["failure_classification"])

    def test_legacy_repair_schema(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("CREATE TABLE ci_repair(repository TEXT,run_id INTEGER,attempt INTEGER,head_sha TEXT,state TEXT,tries INTEGER)")
            db.execute("INSERT INTO ci_repair VALUES(?,?,?,?,?,?)",(*self.key,"blocked",1))
        row=snapshot(self.path)["incidents"][0]
        self.assertEqual(row["r_state"],"blocked")
        self.assertIsNone(row["decision_reason"])
        self.assertIsNone(row["failure_classification"])

    def test_nonblocked_state_masks_decision(self):
        RepairQueue(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state,decision_reason) VALUES(?,?,?,?,'dispatched','authorization_denied')",self.key)
        self.assertIsNone(snapshot(self.path)["incidents"][0]["decision_reason"])

    def test_historical_observation_separate_from_repair(self):
        from ci_sentinel_history import HistoricalEvidence
        HistoricalEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_historical_evidence VALUES(?,?,?,?,?,?,?)",
                       (*self.key,"newer_attempt_succeeded",2,"2026-01-02"))
        row=snapshot(self.path)["incidents"][0]
        self.assertEqual(row["historical_observation"],"newer_attempt_succeeded")
        self.assertEqual(row["historical_attempt"],2)
        self.assertIsNone(row["r_state"])
        self.assertEqual(row["conclusion"],"failure")

    def test_invalid_historical_observation_masked(self):
        from ci_sentinel_history import HistoricalEvidence
        HistoricalEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_historical_evidence VALUES(?,?,?,?,?,?,?)",
                       (*self.key,"SECRET_RAW_LOG",2,"2026-01-02"))
        row=snapshot(self.path)["incidents"][0]
        self.assertEqual(row["historical_observation"],"unverified")
        self.assertIsNone(row["historical_attempt"])
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE ci_historical_evidence SET observation='newer_attempt_succeeded',observed_attempt=1")
        self.assertEqual(snapshot(self.path)["incidents"][0]["historical_observation"],"unverified")

    def test_other_attempt_history_not_joined(self):
        from ci_sentinel_history import HistoricalEvidence
        HistoricalEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_historical_evidence VALUES(?,?,?,?,?,?,?)",
                       (self.key[0],self.key[1],2,self.key[3],"newer_attempt_succeeded",3,"2026-01-02"))
        self.assertIsNone(snapshot(self.path)["incidents"][0]["historical_observation"])

    def test_replacement_evidence_no_duplicate_incidents(self):
        from ci_sentinel_replacement_ledger import ReplacementEvidence
        ReplacementEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.executemany("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                [(*self.key,124,1,"b"*40,9,7,"2026-01-02"),
                 (*self.key,125,1,"c"*40,9,7,"2026-01-03")])
        rows=snapshot(self.path)["incidents"]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["replacement_evidence"]["replacement_run_id"],125)
        self.assertIsNone(rows[0]["r_state"])
        self.assertEqual(rows[0]["conclusion"],"failure")

    def test_replacement_evidence_other_attempt_not_joined(self):
        from ci_sentinel_replacement_ledger import ReplacementEvidence
        ReplacementEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                (self.key[0],self.key[1],2,self.key[3],124,1,"b"*40,9,7,"2026-01-02"))
        self.assertIsNone(snapshot(self.path)["incidents"][0]["replacement_evidence"])

    def test_invalid_replacement_evidence_masked(self):
        from ci_sentinel_replacement_ledger import ReplacementEvidence
        ReplacementEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                (*self.key,124,1,"SECRET_RAW_LOG",9,7,"2026-01-02"))
        self.assertIsNone(snapshot(self.path)["incidents"][0]["replacement_evidence"])

    def test_missing_database_not_created(self):
        path=self.path.parent/"missing.db"
        with self.assertRaises(sqlite3.Error):
            snapshot(path)
        self.assertFalse(path.exists())

    def test_bounded_snapshot(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.executemany("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES (?,?,?,?,?,?)",
                [(self.key[0],i,1,self.key[3],"failure","2026-01-02") for i in range(200,405)])
        data=snapshot(self.path)
        self.assertEqual(len(data["incidents"]),200)
        self.assertTrue(data["truncated"])

if __name__=="__main__":
    unittest.main()
