import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from ci_sentinel import IncidentStore
from ci_sentinel_repair import RepairQueue
from contextlib import closing
import sqlite3

REPO="CodePhrex/PhrexDNA"
SHA="a"*40
KEY={"repository":REPO,"run_id":123,"attempt":1,"head_sha":SHA}
GOOD=dict(KEY,state="diagnosed",failed_jobs=[{"job_id":77,"classification":"test_failure"}])

class RepairTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"incidents.db"
        IncidentStore(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES (?,?,?,?,?,?)",(REPO,123,1,SHA,"failure","2026-01-01"))
        self.now=1000
        self.q=RepairQueue(self.path,lambda:self.now)
        self.api=Mock()
        self.authorize=Mock(return_value=True)
        self.send=Mock(return_value={"status":"accepted","receipt":"fixture-1"})
        self.diagnostic=patch("ci_sentinel_repair.diagnose",return_value=GOOD)
        self.diag=self.diagnostic.start()
        self.addCleanup(self.diagnostic.stop)

    def dispatch(self):
        return self.q.dispatch_one(self.api,self.authorize,self.send,{REPO})

    def test_disabled_default(self):
        self.assertEqual(self.q.dispatch_one(self.api,self.authorize,self.send),"disabled")
        self.send.assert_not_called()

    def test_denied_before_side_effect(self):
        self.authorize.return_value=False
        self.assertEqual(self.dispatch(),"blocked")
        self.send.assert_not_called()

    def test_stale_before_dispatch(self):
        self.diag.side_effect=[GOOD,{"state":"stale"}]
        self.assertEqual(self.dispatch(),"stale")
        self.send.assert_not_called()

    def test_persistent_authorization_reason(self):
        self.authorize.return_value=False
        self.assertEqual(self.dispatch(),"blocked")
        RepairQueue(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT decision_reason,failure_classification FROM ci_repair").fetchone(),
                             ("authorization_denied","test_failure"))
        self.send.assert_not_called()

    def test_diagnostic_reason(self):
        self.diag.return_value={"state":"blocked","reason":"unsupported_event"}
        self.assertEqual(self.dispatch(),"blocked")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT decision_reason FROM ci_repair").fetchone()[0],"unsupported_event")

    def test_untrusted_reason_not_saved(self):
        self.diag.return_value={"state":"blocked","reason":"arbitrary log text"}
        self.assertEqual(self.dispatch(),"blocked")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT decision_reason FROM ci_repair").fetchone()[0],"diagnostic_unverified")

    def test_legacy_schema_migration(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("DROP TABLE ci_repair")
            db.execute("""CREATE TABLE ci_repair(repository TEXT,run_id INTEGER,attempt INTEGER,head_sha TEXT,state TEXT,
                tries INTEGER,next_at REAL,lease_until REAL,token TEXT,receipt TEXT,
                PRIMARY KEY(repository,run_id,attempt,head_sha))""")
            db.execute("INSERT INTO ci_repair VALUES(?,?,?,?,?,?,?,?,?,?)",(REPO,123,1,SHA,"blocked",1,0,0,None,None))
        RepairQueue(self.path)
        RepairQueue(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,decision_reason,failure_classification FROM ci_repair").fetchone(),
                             ("blocked",None,None))

    def test_restart_dedup(self):
        self.assertEqual(self.dispatch(),"dispatched")
        self.q=RepairQueue(self.path,lambda:self.now)
        self.assertEqual(self.dispatch(),"idle")
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[1],f"{REPO}:123:1:{SHA}")

    def test_bounded_retry(self):
        self.send.return_value={"status":"not_started","retryable":True}
        self.assertEqual(self.dispatch(),"pending")
        self.assertEqual(self.dispatch(),"idle")
        self.now+=30
        self.assertEqual(self.dispatch(),"pending")
        self.now+=60
        self.assertEqual(self.dispatch(),"dead")
        self.assertEqual(self.dispatch(),"idle")

    def test_ambiguous_delivery(self):
        self.send.side_effect=TimeoutError()
        self.assertEqual(self.dispatch(),"uncertain")
        self.assertEqual(self.dispatch(),"idle")
        self.send.assert_called_once()

    def test_expired_lease(self):
        item=self.q.claim({REPO})
        self.assertIsNotNone(item)
        self.assertIsNone(self.q.claim({REPO}))
        self.now+=301
        self.assertIsNone(self.q.claim({REPO}))
        self.assertEqual(self.q.finish(item,"dispatched","late"),"uncertain")

    def test_expiry_during_authorization(self):
        def authorize(_):
            self.now+=301
            return True
        self.authorize.side_effect=authorize
        self.assertEqual(self.dispatch(),"uncertain")
        self.send.assert_not_called()

    def test_verified_recovery(self):
        self.assertEqual(self.dispatch(),"dispatched")
        newsha="b"*40
        old={"workflow_id":99,"event":"pull_request","pull_requests":[{"number":6}]}
        new=dict(old,id=124,repository={"full_name":REPO},head_repository={"full_name":REPO},
                 head_sha=newsha,status="completed",conclusion="success",run_attempt=1)
        self.api.run.side_effect=lambda repo,run:old if run==123 else new
        self.api.pr.return_value={"state":"open","draft":False,"head":{"sha":newsha,"repo":{"full_name":REPO}},
                                   "base":{"ref":"main","repo":{"full_name":REPO}}}
        self.api.jobs.return_value=[{"run_id":124,"run_attempt":1,"status":"completed","conclusion":"success","name":"test"}]
        self.assertFalse(self.q.verify_recovery(KEY,self.api,124,newsha,99,["missing"],6))
        self.assertTrue(self.q.verify_recovery(KEY,self.api,124,newsha,99,["test"],6))
        self.assertFalse(self.q.verify_recovery(KEY,self.api,124,newsha,99,["test"],6))

if __name__=="__main__":
    unittest.main()
