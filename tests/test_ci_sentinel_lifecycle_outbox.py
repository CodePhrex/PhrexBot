import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from ci_sentinel import IncidentStore
from ci_sentinel_outbox import CHANNEL,MAX_ATTEMPTS
from ci_sentinel_lifecycle_outbox import LifecycleOutbox

class LifecycleOutboxTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"db.sqlite3"
        IncidentStore(self.path)
        self.key=("CodePhrex/PhrexBot",123,1,"a"*40)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES(?,?,?,?,?,?)",(*self.key,"failure","2026-01-01"))
        self.now=100
        self.q=LifecycleOutbox(self.path,lambda:self.now)

    def test_deduplication_persists(self):
        self.assertTrue(self.q.enqueue(*self.key,"dispatched"))
        self.assertFalse(LifecycleOutbox(self.path).enqueue(*self.key,"dispatched"))
        self.assertTrue(self.q.enqueue(*self.key,"review_required"))

    def test_unknown_incident_rejected(self):
        self.assertFalse(self.q.enqueue(self.key[0],999,1,self.key[3],"blocked"))
        self.assertFalse(self.q.enqueue(*self.key,"invalid"))

    def test_confirmed_delivery(self):
        self.q.enqueue(*self.key,"dispatched")
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(self.q.dispatch_one(send),"sent")
        self.assertEqual(self.q.dispatch_one(send),"idle")
        send.assert_called_once()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,slack_ts FROM ci_lifecycle_outbox").fetchone(),("sent","1.000002"))

    def test_rate_limit_delay_and_ceiling(self):
        self.q.enqueue(*self.key,"blocked")
        send=Mock(return_value={"ok":False,"error":"ratelimited","retry_after":10})
        for i in range(MAX_ATTEMPTS):
            self.assertEqual(self.q.dispatch_one(send),"retry" if i<MAX_ATTEMPTS-1 else "dead")
            self.assertEqual(self.q.dispatch_one(send),"idle")
            self.now+=10
        self.assertEqual(self.q.dispatch_one(send),"idle")
        self.assertEqual(send.call_count,MAX_ATTEMPTS)

    def test_ambiguous_delivery_not_retried(self):
        self.q.enqueue(*self.key,"uncertain")
        send=Mock(side_effect=OSError)
        self.assertEqual(self.q.dispatch_one(send),"uncertain")
        self.now+=1000
        self.assertEqual(self.q.dispatch_one(send),"idle")
        send.assert_called_once()

    def test_expired_lease_and_stale_receipt(self):
        self.q.enqueue(*self.key,"review_required")
        item=self.q.claim()
        self.assertIsNone(self.q.claim())
        self.now+=121
        self.assertIsNone(self.q.claim())
        self.assertEqual(self.q.finish(item,"sent","late"),"uncertain")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,slack_ts FROM ci_lifecycle_outbox").fetchone(),("uncertain",None))

    def test_wrong_channel_is_uncertain(self):
        self.q.enqueue(*self.key,"recovered")
        self.assertEqual(self.q.dispatch_one(Mock(return_value={"ok":True,"channel":"wrong","ts":"1"})),"uncertain")


    def test_blocked_details_from_exact_incident(self):
        from ci_sentinel_repair import RepairQueue
        RepairQueue(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state,
                decision_reason,failure_classification) VALUES(?,?,?,?,'blocked',?,?)""",
                (*self.key,"authorization_denied","test_failure"))
        self.q.enqueue(*self.key,"blocked")
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(self.q.dispatch_one(send),"sent")
        body=send.call_args.args[1]
        self.assertIn("Repair authorization denied",body)
        self.assertIn("Test failure",body)
        self.assertIn("Not verified by this notification",body)
        self.assertEqual(self.q.dispatch_one(send),"idle")

    def test_legacy_missing_metadata(self):
        self.q.enqueue(*self.key,"blocked")
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(self.q.dispatch_one(send),"sent")
        self.assertIn("Not recorded / unverified",send.call_args.args[1])

    def test_unknown_metadata_never_rendered(self):
        from ci_sentinel_lifecycle import detailed_message
        body=detailed_message(*self.key,"blocked","<!channel>","SECRET_RAW_LOG")
        self.assertNotIn("<!channel>",body)
        self.assertNotIn("SECRET_RAW_LOG",body)
        self.assertIn("Not recorded / unverified",body)

    def test_other_attempt_metadata_not_used(self):
        from ci_sentinel_repair import RepairQueue
        RepairQueue(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state,
                decision_reason,failure_classification) VALUES(?,?,?,?,'blocked',?,?)""",
                (self.key[0],self.key[1],2,self.key[3],"authorization_denied","test_failure"))
        self.q.enqueue(*self.key,"blocked")
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(self.q.dispatch_one(send),"sent")
        self.assertNotIn("Repair authorization denied",send.call_args.args[1])
        self.assertIn("Not recorded / unverified",send.call_args.args[1])

    def test_historical_context_in_blocked_notification(self):
        from ci_sentinel_history import HistoricalEvidence
        from ci_sentinel_replacement_ledger import ReplacementEvidence
        HistoricalEvidence(self.path)
        ReplacementEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_historical_evidence VALUES(?,?,?,?,?,?,?)",
                (*self.key,"newer_attempt_succeeded",2,"2026-01-02"))
            db.execute("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                (*self.key,124,1,"b"*40,9,7,"2026-01-03"))
        self.q.enqueue(*self.key,"blocked")
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(self.q.dispatch_one(send),"sent")
        body=send.call_args.args[1]
        self.assertIn("Newer attempt succeeded (attempt 2)",body)
        self.assertIn("https://github.com/CodePhrex/PhrexBot/actions/runs/124",body)
        self.assertIn("do not establish Sentinel causation",body)
        self.assertEqual(self.q.dispatch_one(send),"idle")

    def test_invalid_historical_context_not_rendered(self):
        from ci_sentinel_history import HistoricalEvidence
        from ci_sentinel_replacement_ledger import ReplacementEvidence
        HistoricalEvidence(self.path)
        ReplacementEvidence(self.path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_historical_evidence VALUES(?,?,?,?,?,?,?)",
                (*self.key,"SECRET_RAW_LOG",2,"2026-01-02"))
            db.execute("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                (*self.key,124,1,"<!channel>",9,7,"2026-01-03"))
        self.q.enqueue(*self.key,"blocked")
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(self.q.dispatch_one(send),"sent")
        body=send.call_args.args[1]
        self.assertNotIn("SECRET_RAW_LOG",body)
        self.assertNotIn("<!channel>",body)
        self.assertNotIn("Recorded successful replacement",body)

    def test_other_attempt_history_not_rendered(self):
        from ci_sentinel_history import HistoricalEvidence
        from ci_sentinel_replacement_ledger import ReplacementEvidence
        HistoricalEvidence(self.path)
        ReplacementEvidence(self.path)
        other=(self.key[0],self.key[1],2,self.key[3])
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO ci_historical_evidence VALUES(?,?,?,?,?,?,?)",
                (*other,"newer_attempt_succeeded",3,"2026-01-02"))
            db.execute("INSERT INTO ci_replacement_evidence VALUES(?,?,?,?,?,?,?,?,?,?)",
                (*other,124,1,"b"*40,9,7,"2026-01-03"))
        self.q.enqueue(*self.key,"blocked")
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.000002"})
        self.assertEqual(self.q.dispatch_one(send),"sent")
        self.assertNotIn("Newer attempt succeeded",send.call_args.args[1])
        self.assertNotIn("Recorded successful replacement",send.call_args.args[1])

    def test_expired_receipt_without_second_claim_is_uncertain(self):
        self.q.enqueue(*self.key,"review_required")
        item=self.q.claim()
        self.now+=121
        self.assertEqual(self.q.finish(item,"sent","late"),"uncertain")
        self.assertIsNone(self.q.claim())
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,slack_ts FROM ci_lifecycle_outbox").fetchone(),("uncertain",None))

    def test_receipt_at_exact_lease_boundary(self):
        self.q.enqueue(*self.key,"review_required")
        item=self.q.claim()
        self.now+=120
        self.assertEqual(self.q.finish(item,"sent","late"),"uncertain")
        self.assertIsNone(self.q.claim())
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,slack_ts FROM ci_lifecycle_outbox").fetchone(),("uncertain",None))

    def test_restart_quarantines_abandoned_delivery(self):
        self.q.enqueue(*self.key,"review_required")
        self.assertIsNotNone(self.q.claim())
        self.now+=121
        restarted=LifecycleOutbox(self.path,lambda:self.now)
        send=Mock()
        self.assertEqual(restarted.dispatch_one(send),"idle")
        send.assert_not_called()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,token FROM ci_lifecycle_outbox").fetchone(),("uncertain",None))

    def test_malformed_receipts_are_quarantined(self):
        for ts in (" ", "1", "1.2", "1.000002\n", "١.000002", "<!channel>"):
            with self.subTest(ts=ts):
                with closing(sqlite3.connect(self.path)) as db,db:
                    db.execute("DELETE FROM ci_lifecycle_outbox")
                self.q.enqueue(*self.key,"dispatched")
                send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":ts})
                self.assertEqual(self.q.dispatch_one(send),"uncertain")
                self.assertEqual(self.q.dispatch_one(send),"idle")
                send.assert_called_once()

    def test_render_failure_quarantines_without_sending(self):
        self.q.enqueue(*self.key,"blocked")
        self.q.render=Mock(side_effect=RuntimeError)
        send=Mock()
        self.assertEqual(self.q.dispatch_one(send),"uncertain")
        self.assertEqual(self.q.dispatch_one(send),"idle")
        send.assert_not_called()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,token FROM ci_lifecycle_outbox").fetchone(),("uncertain",None))
