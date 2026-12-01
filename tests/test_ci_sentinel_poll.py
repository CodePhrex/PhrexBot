import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import Mock
from ci_sentinel import IncidentStore
from ci_sentinel_poll import GitHubPoller

REPO="CodePhrex/PhrexBot"
NOW=datetime(2026,12,1,8,tzinfo=timezone.utc)
def run(**changes):
    item={"id":123,"run_attempt":1,"head_sha":"a"*40,"repository":{"full_name":REPO},
          "head_repository":{"full_name":REPO},"updated_at":NOW.isoformat(),"status":"completed","conclusion":"failure"}
    item.update(changes)
    return item

class PollTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"incidents.db"
        self.fetch=Mock(return_value=[run()])
        self.poller=GitHubPoller(self.path,self.fetch,lambda:NOW)
    def test_durable_deduplication(self):
        self.assertEqual(self.poller.poll(REPO),1)
        self.assertEqual(GitHubPoller(self.path,self.fetch,lambda:NOW).poll(REPO),0)
        self.assertEqual(len(IncidentStore(self.path).pending()),1)
    def test_initial_window_and_success(self):
        self.fetch.return_value=[run(updated_at=(NOW-timedelta(hours=1)).isoformat()),run(conclusion="success")]
        self.assertEqual(self.poller.poll(REPO),0)
        self.fetch.assert_called_once_with(REPO,NOW-timedelta(minutes=10))
    def test_foreign_head(self):
        self.fetch.return_value=[run(head_repository={"full_name":"Other/Repo"})]
        self.assertEqual(self.poller.poll(REPO),0)
    def test_invalid_identity_no_partial_write(self):
        self.fetch.return_value=[run(),run(id=-1)]
        with self.assertRaises(ValueError):
            self.poller.poll(REPO)
        self.assertEqual(IncidentStore(self.path).pending(),[])
    def test_allowlist(self):
        with self.assertRaises(ValueError):
            self.poller.poll("Other/Repo")
        self.fetch.assert_not_called()
    def test_incomplete_window_rejected(self):
        self.fetch.return_value=[run()]*100
        with self.assertRaises(ValueError):
            self.poller.poll(REPO)
        self.assertEqual(IncidentStore(self.path).pending(),[])

if __name__=="__main__":
    unittest.main()
