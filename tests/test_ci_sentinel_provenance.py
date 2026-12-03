import unittest
from unittest.mock import Mock
from ci_sentinel_provenance import resolve_pr

class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.repo="CodePhrex/PhrexBot"
        self.run=dict(repository={"full_name":self.repo},head_repository={"full_name":self.repo},
                      head_sha="a"*40,head_branch="feature",event="push",pull_requests=[])
        self.api=Mock()
        self.api.commit_prs.return_value=[{"number":7}]
        self.api.pr.return_value=dict(number=7,state="open",draft=False,
            head={"sha":"b"*40,"ref":"feature","repo":{"full_name":self.repo}},
            base={"ref":"main","repo":{"full_name":self.repo}})
        self.api.is_ancestor.return_value=True
    def resolve(self):
        return resolve_pr(self.repo,self.run,self.api)
    def test_commit_association(self):
        self.assertEqual(self.resolve(),7)
        self.api.commit_prs.assert_called_once_with(self.repo,"a"*40)
    def test_direct_association(self):
        self.run["pull_requests"]=[{"number":7}]
        self.assertEqual(self.resolve(),7)
        self.api.commit_prs.assert_not_called()
    def test_ambiguous(self):
        self.api.commit_prs.return_value=[{"number":7},{"number":8}]
        self.assertIsNone(self.resolve())
    def test_foreign(self):
        self.api.pr.return_value["head"]["repo"]["full_name"]="Other/Repo"
        self.assertIsNone(self.resolve())
    def test_branch_mismatch(self):
        self.api.pr.return_value["head"]["ref"]="other"
        self.assertIsNone(self.resolve())
    def test_divergent(self):
        self.api.is_ancestor.return_value=False
        self.assertIsNone(self.resolve())
    def test_merged(self):
        self.api.pr.return_value.update(state="closed",merged=True,merged_at="2026-01-03T00:00:00Z",merge_commit_sha="c"*40)
        self.api.main_sha.return_value="d"*40
        self.assertEqual(self.resolve(),7)
        self.api.is_ancestor.assert_any_call(self.repo,"c"*40,"d"*40)
    def test_closed_unmerged(self):
        self.api.pr.return_value.update(state="closed",merged=False)
        self.assertIsNone(self.resolve())
    def test_unavailable(self):
        self.api.commit_prs.side_effect=RuntimeError("unavailable")
        self.assertIsNone(self.resolve())
