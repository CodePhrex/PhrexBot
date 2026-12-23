import unittest
import tempfile
import sqlite3
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from ci_sentinel import IncidentStore
from ci_sentinel_repair import RepairQueue
from ci_sentinel_validation import ValidationLedger
from ci_sentinel_lifecycle_worker import reconcile,cycle
from ci_sentinel_outbox import CHANNEL

class LifecycleWorkerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.db"
        IncidentStore(self.path)
        RepairQueue(self.path)
        self.key=("CodePhrex/PhrexBot",123,1,"a"*40)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES(?,?,?,?,?,?)",(*self.key,"failure","2026-01-01"))
            db.execute("INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state) VALUES(?,?,?,?,?)",(*self.key,"dispatched"))

    def events(self):
        with closing(sqlite3.connect(self.path)) as db:
            return {r[0] for r in db.execute("SELECT event FROM ci_lifecycle_outbox")}

    def test_reconcile_idempotent(self):
        self.assertEqual(reconcile(self.path),1)
        self.assertEqual(reconcile(self.path),0)
        self.assertEqual(self.events(),{"dispatched"})

    def test_validation_evidence(self):
        ValidationLedger(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_candidate_validation VALUES(?,?,?,?,?,?,?,?,?)",
                       (*self.key,"b"*64,1,"review_required",1.0,"passed"))
        self.assertEqual(reconcile(self.path),3)
        self.assertEqual(self.events(),{"dispatched","review_required","regression_passed"})

    def test_quarantine_masks_success(self):
        ValidationLedger(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_candidate_validation VALUES(?,?,?,?,?,?,?,?,?)",
                       (*self.key,"b"*64,1,"quarantined",1.0,"passed"))
        self.assertEqual(reconcile(self.path),3)
        self.assertEqual(self.events(),{"dispatched","quarantined","unverified"})

    def test_recovery(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE ci_repair SET state='recovered'")
        self.assertEqual(reconcile(self.path),1)
        self.assertEqual(self.events(),{"recovered"})

    def test_cycle_delivery(self):
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(cycle(self.path,send),{"enqueued":1,"delivery":"sent"})
        self.assertEqual(cycle(self.path,send),{"enqueued":0,"delivery":"idle"})
        send.assert_called_once()

    def add_replacement(self):
        from ci_sentinel_replacement_ledger import ReplacementEvidence
        ReplacementEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (*self.key,456,1,"b"*40,9,7,"2026-01-02"))

    def test_replacement_distinct_from_blocked(self):
        from ci_sentinel_lifecycle_outbox import LifecycleOutbox
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE ci_repair SET state='blocked'")
        self.assertEqual(reconcile(self.path),1)
        out=LifecycleOutbox(self.path)
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(out.dispatch_one(send),"sent")
        self.add_replacement()
        self.assertEqual(reconcile(self.path),1)
        self.assertEqual(reconcile(self.path),0)
        self.assertEqual(out.dispatch_one(send),"sent")
        self.assertEqual(out.dispatch_one(send),"idle")
        body=send.call_args.args[1]
        self.assertIn("Independent successful replacement",body)
        self.assertIn("run 456",body)
        self.assertIn("do not establish Sentinel causation",body)
        self.assertNotIn("Repair blocked by policy",body)
        self.assertEqual(send.call_count,2)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state FROM ci_repair").fetchone()[0],"blocked")

    def test_missing_replacement_fails_closed(self):
        from ci_sentinel_lifecycle_outbox import LifecycleOutbox
        out=LifecycleOutbox(self.path)
        out.enqueue(*self.key,"replacement_observed")
        send=Mock()
        self.assertEqual(out.dispatch_one(send),"dead")
        send.assert_not_called()

    def test_multiple_replacements_deduplicated(self):
        self.add_replacement()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (*self.key,789,1,"c"*40,9,7,"2026-01-03"))
        self.assertEqual(reconcile(self.path),2)
        self.assertEqual(reconcile(self.path),0)
        self.assertEqual(self.events(),{"dispatched","replacement_observed"})
