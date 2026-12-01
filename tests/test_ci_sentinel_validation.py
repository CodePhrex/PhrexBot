import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from ci_sentinel_repair import RepairQueue
from ci_sentinel_validation import ValidationLedger

class LedgerTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"test.sqlite3"
        RepairQueue(self.path)
        self.item=dict(repository="CodePhrex/PhrexBot",run_id=123,attempt=1,
                       head_sha="a"*40,state="dispatched",receipt="fixture")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state,receipt) VALUES(?,?,?,?,?,?)",tuple(self.item.values()))
        self.ledger=ValidationLedger(self.path,clock=lambda:123.0)
        self.evidence=dict(state="review_required",head_sha="a"*40,patch_sha256="b"*64,changed_files=1)

    def inspect(self):
        return self.ledger.inspect(self.item,"unused","unused",lambda *args:self.evidence)

    def record(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("SELECT disposition,patch_sha256,regression_status,inspected_at FROM ci_candidate_validation").fetchone()

    def test_persistent_evidence(self):
        self.assertEqual(self.inspect(),"review_required")
        self.ledger=ValidationLedger(self.path,clock=lambda:123.0)
        self.assertEqual(self.record(),("review_required","b"*64,"unverified",123.0))
        self.assertEqual(self.inspect(),"review_required")

    def test_changed_patch_sticky_quarantine(self):
        self.inspect()
        self.evidence["patch_sha256"]="c"*64
        self.assertEqual(self.inspect(),"quarantined")
        self.evidence["patch_sha256"]="b"*64
        self.assertEqual(self.inspect(),"quarantined")
        self.assertEqual(self.record()[2],"unverified")

    def test_missing_evidence(self):
        self.inspect()
        self.evidence=None
        self.assertEqual(self.inspect(),"quarantined")
        self.assertIsNone(self.record()[1])

    def test_wrong_head(self):
        self.evidence["head_sha"]="c"*40
        self.assertEqual(self.inspect(),"quarantined")

    def test_stale_queue_receipt(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE ci_repair SET state='uncertain'")
        self.assertEqual(self.inspect(),"quarantined")

    def test_invalid_digest(self):
        self.evidence["patch_sha256"]="invalid"
        self.assertEqual(self.inspect(),"quarantined")
