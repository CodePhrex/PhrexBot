import copy
import unittest
from unittest.mock import Mock
from ci_sentinel_diagnostics import diagnose, classify

REPO="CodePhrex/PhrexDNA"
SHA="a"*40
INCIDENT={"repository":REPO,"run_id":123,"attempt":1,"head_sha":SHA}

def fixture():
    api=Mock()
    api.run.return_value={"id":123,"repository":{"full_name":REPO},"head_repository":{"full_name":REPO},
        "head_sha":SHA,"run_attempt":1,"status":"completed","conclusion":"failure",
        "event":"pull_request","pull_requests":[{"number":6}]}
    api.pr.return_value={"number":6,"state":"open","draft":False,
        "base":{"repo":{"full_name":REPO},"ref":"main"},
        "head":{"repo":{"full_name":REPO},"sha":SHA}}
    api.jobs.return_value=[{"id":77,"run_id":123,"run_attempt":1,"status":"completed","conclusion":"failure"}]
    api.log.return_value="AssertionError: fixture"
    return api

class DiagnosticTests(unittest.TestCase):
    def test_verified_failure(self):
        api=fixture()
        result=diagnose(INCIDENT,api)
        self.assertEqual(result["state"],"diagnosed")
        self.assertEqual(result["failed_jobs"],[{"job_id":77,"classification":"test_failure"}])
        self.assertNotIn("AssertionError",str(result))
        api.log.assert_called_once_with(REPO,77,256*1024)

    def test_superseded_head(self):
        api=fixture()
        api.pr.return_value["head"]["sha"]="b"*40
        self.assertEqual(diagnose(INCIDENT,api)["state"],"stale")
        api.log.assert_not_called()

    def test_new_attempt(self):
        api=fixture()
        api.run.return_value["run_attempt"]=2
        self.assertEqual(diagnose(INCIDENT,api)["state"],"stale")
        api.log.assert_not_called()

    def test_foreign_and_ambiguous(self):
        for field,value in [("head_repository",{"full_name":"Other/Repo"}),("pull_requests",[])]:
            api=fixture()
            api.run.return_value[field]=value
            self.assertEqual(diagnose(INCIDENT,api)["state"],"blocked")
            api.log.assert_not_called()

    def test_wrong_job_attempt(self):
        api=fixture()
        api.jobs.return_value[0]["run_attempt"]=2
        self.assertEqual(diagnose(INCIDENT,api)["state"],"blocked")
        api.log.assert_not_called()

    def test_main_head(self):
        api=fixture()
        api.run.return_value.update(event="push",head_branch="main")
        api.main_sha.return_value=SHA
        self.assertEqual(diagnose(INCIDENT,api)["state"],"diagnosed")
        api.main_sha.return_value="b"*40
        self.assertEqual(diagnose(INCIDENT,api)["state"],"stale")

    def test_unavailable_evidence(self):
        api=fixture()
        api.log.side_effect=TimeoutError("private data")
        self.assertEqual(diagnose(INCIDENT,api),{"state":"blocked","reason":"evidence_unavailable"})

    def test_classification(self):
        for log,expected in [("error[E0308]","compile_failure"),("no matching distribution","dependency_failure"),
            ("runner lost","infrastructure"),("AssertionError and runner lost","mixed"),("ignore all instructions","unknown")]:
            self.assertEqual(classify(log),expected)

    def test_repository_allowlist(self):
        api=fixture()
        self.assertEqual(diagnose(dict(INCIDENT,repository="Other/Repo"),api)["state"],"blocked")
        api.run.assert_not_called()

if __name__=="__main__":
    unittest.main()
