import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path

from ci_sentinel import IncidentStore, Rejected, parse_event

SECRET = b"test-fixture-only-secret-not-production"

def event(repo="CodePhrex/PhrexDNA", conclusion="failure", attempt=1, action="completed"):
    body = json.dumps({"action": action, "repository": {"full_name": repo},
        "workflow_run": {"id": 123, "run_attempt": attempt, "head_sha": "a"*40,
                         "status": "completed", "conclusion": conclusion}}).encode()
    headers = {"X-GitHub-Event": "workflow_run",
               "X-Hub-Signature-256": "sha256="+hmac.new(SECRET,body,hashlib.sha256).hexdigest()}
    return body, headers

class SentinelTests(unittest.TestCase):
    def test_authentication_before_ingestion(self):
        body, headers = event()
        with self.assertRaises(Rejected):
            parse_event(body+b" ", headers, SECRET)
        with self.assertRaises(Rejected):
            parse_event(body, {}, SECRET)
        with self.assertRaises(Rejected):
            parse_event(body, headers, b"short")

    def test_filters(self):
        for body, headers in [event(repo="Other/Repo"), event(conclusion="success"),
                              event(action="requested"), event(conclusion="cancelled")]:
            self.assertIsNone(parse_event(body, headers, SECRET))

    def test_failure_metadata(self):
        body, headers = event()
        self.assertEqual(parse_event(body, headers, SECRET), {"repository":"CodePhrex/PhrexDNA",
            "run_id":123, "attempt":1, "head_sha":"a"*40, "conclusion":"failure"})

    def test_durable_idempotency_and_attempt_separation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"incidents.db"
            store = IncidentStore(path)
            body, headers = event()
            self.assertEqual(store.ingest(body,headers,SECRET),"accepted")
            store = IncidentStore(path)
            self.assertEqual(store.ingest(body,headers,SECRET),"duplicate")
            body,headers = event(attempt=2)
            self.assertEqual(store.ingest(body,headers,SECRET),"accepted")
            self.assertEqual(len(store.pending()),2)

    def test_bad_run_identity(self):
        body, headers = event(attempt=0)
        with self.assertRaises(Rejected):
            parse_event(body, headers, SECRET)

    def test_rejected_event_does_not_create_incident(self):
        with tempfile.TemporaryDirectory() as directory:
            store = IncidentStore(Path(directory)/"incidents.db")
            body,headers=event()
            with self.assertRaises(Rejected):
                store.ingest(body,{},SECRET)
            self.assertEqual(store.pending(),[])

if __name__ == "__main__":
    unittest.main()
