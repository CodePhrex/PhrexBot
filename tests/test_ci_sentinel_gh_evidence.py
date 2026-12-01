import json
import unittest
from unittest.mock import Mock
from ci_sentinel_gh_evidence import GhEvidence

REPO="CodePhrex/PhrexBot"

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.api=GhEvidence("gh")
        self.job={"id":11,"run_id":21,"run_attempt":2}
        self.api._read=Mock(side_effect=[
            json.dumps({"total_count":1,"jobs":[self.job]}).encode(),
            json.dumps(self.job).encode(),
            b"AssertionError: fixture",
            json.dumps(self.job).encode(),
        ])

    def test_verified_log(self):
        self.api.jobs(REPO,21,2)
        self.assertEqual(self.api.log(REPO,11,262144),"AssertionError: fixture")
        self.api._read.assert_any_call(["run","view","21","--repo",REPO,"--job","11","--log-failed"],262144)

    def test_unverified_log(self):
        with self.assertRaises(ValueError):
            self.api.log(REPO,11,100)
        self.api._read.assert_not_called()

    def test_scope(self):
        with self.assertRaises(ValueError):
            self.api.run("Other/Repo",21)
        self.api._read.assert_not_called()

    def test_wrong_attempt(self):
        with self.assertRaises(ValueError):
            self.api.jobs(REPO,21,3)
        self.assertEqual(self.api.identities,{})

    def test_incomplete_jobs(self):
        self.api._read.side_effect=None
        self.api._read.return_value=b'{"total_count":2,"jobs":[]}'
        with self.assertRaises(ValueError):
            self.api.jobs(REPO,21,2)

    def test_changed_job(self):
        self.api._read.side_effect=[
            json.dumps({"total_count":1,"jobs":[self.job]}).encode(),
            json.dumps(dict(self.job,run_attempt=3)).encode(),
        ]
        self.api.jobs(REPO,21,2)
        with self.assertRaises(ValueError):
            self.api.log(REPO,11,100)

if __name__=="__main__":
    unittest.main()
