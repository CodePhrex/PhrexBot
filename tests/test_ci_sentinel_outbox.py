import tempfile
import unittest
from pathlib import Path
from ci_sentinel import IncidentStore
from ci_sentinel_outbox import SlackOutbox, CHANNEL
import hashlib
import hmac
import json

class OutboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"incidents.db"
        self.now=1000
        store=IncidentStore(self.path)
        secret=b"fixture-secret-for-tests-only-12345"
        body=json.dumps({"action":"completed","repository":{"full_name":"CodePhrex/PhrexDNA"},
            "workflow_run":{"id":123,"run_attempt":1,"head_sha":"a"*40,"status":"completed","conclusion":"failure"}}).encode()
        store.ingest(body,{"X-GitHub-Event":"workflow_run","X-Hub-Signature-256":"sha256="+hmac.new(secret,body,hashlib.sha256).hexdigest()},secret)
        self.outbox=SlackOutbox(self.path,lambda:self.now)

    def test_success_and_restart(self):
        calls=[]
        def send(channel,text):
            calls.append((channel,text))
            return {"ok":True,"channel":channel,"ts":"123.456"}
        self.assertEqual(self.outbox.dispatch_one(send),"sent")
        self.assertEqual(SlackOutbox(self.path,lambda:self.now).dispatch_one(send),"idle")
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0][0],CHANNEL)
        self.assertIn("/actions/runs/123",calls[0][1])

    def test_rate_limit_retry(self):
        self.assertEqual(self.outbox.dispatch_one(lambda *_:{"ok":False,"error":"ratelimited","retry_after":20}),"retry")
        self.assertEqual(self.outbox.dispatch_one(lambda *_:self.fail("early retry")),"idle")
        self.now+=20
        self.assertEqual(self.outbox.dispatch_one(lambda *_:{"ok":True,"channel":CHANNEL,"ts":"123.456"}),"sent")

    def test_retry_exhaustion(self):
        for i in range(5):
            self.assertEqual(self.outbox.dispatch_one(lambda *_:{"ok":False,"error":"ratelimited","retry_after":1}),"dead" if i==4 else "retry")
            self.now+=1
        self.assertEqual(self.outbox.dispatch_one(lambda *_:self.fail("exhausted")),"idle")

    def test_ambiguous_delivery_quarantined(self):
        def send(*_):
            raise TimeoutError()
        self.assertEqual(self.outbox.dispatch_one(send),"uncertain")
        self.assertEqual(self.outbox.dispatch_one(lambda *_:self.fail("duplicate")),"idle")

    def test_expired_lease_quarantined(self):
        item=self.outbox.claim()
        self.assertIsNotNone(item)
        self.assertIsNone(SlackOutbox(self.path,lambda:self.now).claim())
        self.now+=121
        self.assertIsNone(self.outbox.claim())
        self.assertFalse(self.outbox.finish(item,"sent","late"))

    def test_wrong_channel_not_acknowledged(self):
        self.assertEqual(self.outbox.dispatch_one(lambda *_:{"ok":True,"channel":"OTHER","ts":"123"}),"uncertain")
        self.assertIsNone(self.outbox.claim())

if __name__=="__main__":
    unittest.main()
