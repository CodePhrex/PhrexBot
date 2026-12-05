import json
import subprocess
import unittest
from unittest.mock import patch
from dataclasses import asdict
from research_isolation import acquire_bounded
from source_intake import intake, source_url

class ResearchIsolationTests(unittest.TestCase):
    @patch("research_isolation.subprocess.run")
    def test_timeout(self,run):
        run.side_effect=subprocess.TimeoutExpired(["python"],5)
        with self.assertRaises(TimeoutError):
            acquire_bounded("nist-csf",timeout=5)
        self.assertEqual(run.call_args.kwargs["timeout"],5)

    @patch("research_isolation.subprocess.run")
    def test_validated_result_and_minimal_environment(self,run):
        data=asdict(intake("nist-csf",source_url("nist-csf"),"Example","Public information"))
        run.return_value=subprocess.CompletedProcess([],0,json.dumps(data).encode())
        with patch.dict("os.environ",{"SLACK_BOT_TOKEN":"synthetic","HTTPS_PROXY":"synthetic"}):
            result=acquire_bounded("nist-csf")
        self.assertEqual(result.digest,data["digest"])
        self.assertNotIn("SLACK_BOT_TOKEN",run.call_args.kwargs["env"])
        self.assertNotIn("HTTPS_PROXY",run.call_args.kwargs["env"])
        self.assertIn("-I",run.call_args.args[0])
        data["digest"]="invalid"
        run.return_value=subprocess.CompletedProcess([],0,json.dumps(data).encode())
        with self.assertRaises(ValueError):
            acquire_bounded("nist-csf")

    @patch("research_isolation.subprocess.run")
    def test_invalid_source_never_launches(self,run):
        with self.assertRaises(ValueError):
            acquire_bounded("unknown")
        with self.assertRaises(ValueError):
            acquire_bounded("nist-csf",timeout=0)
        run.assert_not_called()
