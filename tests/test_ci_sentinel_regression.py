import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock
from ci_sentinel_repair import RepairQueue
from ci_sentinel_regression import validate

class RegressionTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/"test.sqlite3"
        RepairQueue(self.path)
        self.item=dict(repository="CodePhrex/PhrexBot",run_id=123,attempt=1,
                       head_sha="a"*40,state="dispatched",receipt="fixture")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state,receipt) VALUES(?,?,?,?,?,?)",tuple(self.item.values()))
        self.evidence=dict(state="review_required",head_sha="a"*40,patch_sha256="b"*64,changed_files=1)
        self.result=dict(head_sha="a"*40,patch_sha256="b"*64,profile="fixture-v1",
                         baseline_failed=True,candidate_passed=True,isolated=True)
        self.runner=Mock(side_effect=lambda *args:self.result)

    def invoke(self, accepted=True):
        return validate(self.path,self.item,"unused","unused",
                        {"CodePhrex/PhrexBot":"fixture-v1"},self.runner,
                        isolation_accepted=accepted,inspector=lambda *args:self.evidence)

    def test_disabled_default(self):
        self.assertEqual(self.invoke(False),"disabled")
        self.runner.assert_not_called()

    def test_verified_regression(self):
        self.assertEqual(self.invoke(),"passed")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT regression_status,disposition FROM ci_candidate_validation").fetchone(),("passed","review_required"))

    def test_baseline_must_fail(self):
        self.result["baseline_failed"]=False
        self.assertEqual(self.invoke(),"unverified")

    def test_wrong_fingerprint(self):
        self.result["patch_sha256"]="c"*64
        self.assertEqual(self.invoke(),"unverified")

    def test_wrong_profile(self):
        self.result["profile"]="other"
        self.assertEqual(self.invoke(),"unverified")

    def test_candidate_mutation(self):
        def mutate(*args):
            self.evidence["patch_sha256"]="c"*64
            return self.result
        self.runner.side_effect=mutate
        self.assertEqual(self.invoke(),"quarantined")

    def test_runner_failure(self):
        self.runner.side_effect=RuntimeError("fixture")
        self.assertEqual(self.invoke(),"unverified")

    def test_isolation_evidence_required(self):
        self.result["isolated"]=False
        self.assertEqual(self.invoke(),"unverified")
