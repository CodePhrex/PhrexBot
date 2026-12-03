import unittest
from copy import deepcopy
from unittest.mock import Mock
from ci_sentinel_replacement import verify_replacement

class ReplacementTests(unittest.TestCase):
    def setUp(self):
        self.repo="CodePhrex/PhrexBot"
        self.item=dict(repository=self.repo,run_id=100,attempt=1,head_sha="a"*40)
        common=dict(repository={"full_name":self.repo},head_repository={"full_name":self.repo},
                    event="pull_request",head_branch="feature",status="completed",workflow_id=9,pull_requests=[{"number":7}],run_attempt=1)
        self.old=dict(deepcopy(common),id=100,head_sha="a"*40,conclusion="failure",updated_at="2026-01-01T00:00:00Z")
        self.new=dict(deepcopy(common),id=101,head_sha="b"*40,conclusion="success",created_at="2026-01-02T00:00:00Z")
        self.api=Mock()
        self.api.run.side_effect=lambda repo,rid:{100:self.old,101:self.new}[rid]
        self.pr=dict(number=7,state="open",draft=False,head={"sha":"b"*40,"ref":"feature","repo":{"full_name":self.repo}},base={"ref":"main","repo":{"full_name":self.repo}})
        self.api.pr.return_value=self.pr
        self.api.is_ancestor.return_value=True
        self.api.commit_prs.return_value=[]
        self.job=dict(id=1,run_id=101,run_attempt=1,status="completed",conclusion="success",name="test")
        self.api.jobs.return_value=[self.job]
    def verify(self):
        return verify_replacement(self.item,self.api,101,"b"*40,["test"])
    def test_success(self):
        evidence=self.verify()
        self.assertEqual(evidence["observation"],"replacement_run_succeeded")
        self.assertEqual(evidence["replacement_run_id"],101)
        self.assertNotIn("repair_state",evidence)
    def test_wrong_workflow(self):
        self.new["workflow_id"]=10
        self.assertIsNone(self.verify())
    def test_wrong_pr(self):
        self.new["pull_requests"]=[{"number":8}]
        self.assertIsNone(self.verify())
    def test_stale_head(self):
        self.pr["head"]["sha"]="c"*40
        self.assertIsNone(self.verify())
    def test_missing_required_job(self):
        self.job["name"]="other"
        self.assertIsNone(self.verify())
    def test_wrong_job_attempt(self):
        self.job["run_attempt"]=2
        self.assertIsNone(self.verify())
    def test_failed_job(self):
        self.job["conclusion"]="failure"
        self.assertIsNone(self.verify())
    def test_older_run(self):
        self.new["created_at"]="2025-12-31T00:00:00Z"
        self.assertIsNone(self.verify())
    def test_original_attempt_changed(self):
        self.old["run_attempt"]=2
        self.assertIsNone(self.verify())
    def test_foreign_head(self):
        self.new["head_repository"]["full_name"]="Other/Repo"
        self.assertIsNone(self.verify())
    def test_unavailable(self):
        self.api.run.side_effect=RuntimeError("unavailable")
        self.assertIsNone(self.verify())

    def main_push(self):
        for run in (self.old,self.new):
            run.update(event="push",head_branch="main",pull_requests=[])
        self.api.main_sha.return_value="b"*40

    def test_main_push_success(self):
        self.main_push()
        self.assertEqual(self.verify()["pr_number"],0)
        self.api.pr.assert_not_called()

    def test_feature_branch_rejected(self):
        self.main_push()
        self.old["head_branch"]="feature"
        self.assertIsNone(self.verify())

    def test_mixed_event_rejected(self):
        self.main_push()
        self.new["event"]="pull_request"
        self.assertIsNone(self.verify())

    def test_main_moved_rejected(self):
        self.main_push()
        self.api.main_sha.side_effect=["b"*40,"c"*40]
        self.assertIsNone(self.verify())

    def test_push_missing_job_rejected(self):
        self.main_push()
        self.job["name"]="other"
        self.assertIsNone(self.verify())

    def test_same_commit_push_rejected(self):
        self.main_push()
        self.old["head_sha"]="b"*40
        self.item["head_sha"]="b"*40
        self.assertIsNone(self.verify())

    def feature_push(self):
        for run in (self.old,self.new):
            run.update(event="push",head_branch="feature")
        self.pr["head"]["ref"]="feature"
        self.api.is_ancestor.return_value=True

    def test_feature_push_same_pr(self):
        self.feature_push()
        self.assertEqual(self.verify()["pr_number"],7)

    def test_feature_push_unassociated(self):
        self.feature_push()
        self.old["pull_requests"]=[]
        self.assertIsNone(self.verify())

    def test_feature_push_divergent(self):
        self.feature_push()
        self.api.is_ancestor.return_value=False
        self.assertIsNone(self.verify())

    def test_feature_push_wrong_branch(self):
        self.feature_push()
        self.new["head_branch"]="other"
        self.assertIsNone(self.verify())

    def test_merged_pr_provenance(self):
        self.feature_push()
        self.pr.update(state="closed",merged=True,merged_at="2026-01-03T00:00:00Z",merge_commit_sha="c"*40)
        self.api.main_sha.return_value="d"*40
        self.assertEqual(self.verify()["pr_number"],7)
        self.api.is_ancestor.assert_any_call(self.repo,"c"*40,"d"*40)

    def test_closed_unmerged_rejected(self):
        self.feature_push()
        self.pr.update(state="closed",merged=False)
        self.assertIsNone(self.verify())

    def test_merged_pr_not_on_main_rejected(self):
        self.feature_push()
        self.pr.update(state="closed",merged=True,merged_at="2026-01-03T00:00:00Z",merge_commit_sha="c"*40)
        self.api.main_sha.return_value="d"*40
        self.api.is_ancestor.return_value=False
        self.assertIsNone(self.verify())

    def test_recovered_associations(self):
        self.feature_push()
        self.old["pull_requests"]=[]
        self.new["pull_requests"]=[]
        self.api.commit_prs.return_value=[{"number":7}]
        self.assertEqual(self.verify()["pr_number"],7)

    def test_ambiguous_recovered_association(self):
        self.old["pull_requests"]=[]
        self.api.commit_prs.return_value=[{"number":7},{"number":8}]
        self.assertIsNone(self.verify())

    def test_main_divergent_rejected(self):
        self.main_push()
        self.api.is_ancestor.return_value=False
        self.assertIsNone(self.verify())

if __name__=="__main__":
    unittest.main()
