import unittest
from copy import deepcopy
from unittest.mock import Mock
from ci_sentinel_discovery import discover

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        repo="CodePhrex/PhrexBot"
        self.item=dict(repository=repo,run_id=100,attempt=1,head_sha="a"*40)
        common=dict(repository={"full_name":repo},head_repository={"full_name":repo},
                    event="pull_request",head_branch="feature",workflow_id=9,status="completed",
                    pull_requests=[{"number":7}],run_attempt=1)
        self.old=dict(deepcopy(common),id=100,head_sha="a"*40,conclusion="failure",updated_at="2026-01-01T00:00:00Z")
        self.new=dict(deepcopy(common),id=101,head_sha="b"*40,conclusion="success",created_at="2026-01-02T00:00:00Z")
        self.api=Mock()
        self.api.run.return_value=self.old
        self.api.pr.return_value=dict(number=7,state="open",draft=False,
            head={"sha":"b"*40,"ref":"feature","repo":{"full_name":repo}},
            base={"ref":"main","repo":{"full_name":repo}})
        self.api.is_ancestor.return_value=True
        self.api.successful_runs.return_value=[self.new]
    def test_candidate(self):
        self.assertEqual(discover(self.item,self.api),[dict(run_id=101,expected_sha="b"*40)])
    def test_wrong_workflow(self):
        self.new["workflow_id"]=10
        self.assertEqual(discover(self.item,self.api),[])
    def test_missing_pr(self):
        self.old["pull_requests"]=[]
        self.assertEqual(discover(self.item,self.api),[])
        self.api.successful_runs.assert_not_called()
    def test_divergent(self):
        self.api.is_ancestor.return_value=False
        self.assertEqual(discover(self.item,self.api),[])
    def test_older(self):
        self.new["created_at"]="2025-12-31T00:00:00Z"
        self.assertEqual(discover(self.item,self.api),[])
    def test_foreign(self):
        self.new["head_repository"]["full_name"]="Other/Repo"
        self.assertEqual(discover(self.item,self.api),[])
    def test_limit(self):
        self.api.successful_runs.return_value=[self.new]*21
        self.assertEqual(discover(self.item,self.api),[])
    def test_unavailable(self):
        self.api.successful_runs.side_effect=RuntimeError("unavailable")
        self.assertEqual(discover(self.item,self.api),[])
    def test_main_push(self):
        for r in (self.old,self.new):
            r.update(event="push",head_branch="main",pull_requests=[])
        self.api.main_sha.return_value="b"*40
        self.assertEqual(discover(self.item,self.api),[dict(run_id=101,expected_sha="b"*40)])
        self.api.pr.assert_not_called()

    def test_recovered_prs(self):
        self.old["pull_requests"]=[]
        self.new["pull_requests"]=[]
        self.api.commit_prs.return_value=[{"number":7}]
        self.assertEqual(discover(self.item,self.api),[dict(run_id=101,expected_sha="b"*40)])

    def test_ambiguous_recovered_pr(self):
        self.old["pull_requests"]=[]
        self.api.commit_prs.return_value=[{"number":7},{"number":8}]
        self.assertEqual(discover(self.item,self.api),[])
        self.api.successful_runs.assert_not_called()
