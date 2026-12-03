import unittest
from unittest.mock import patch
from ci_sentinel_runtime_preflight import CHECKS
from ci_sentinel_regression_readiness import readiness

REPO = "CodePhrex/PhrexBot"
MODULE = "ci_sentinel_regression_readiness"
class ReadinessTests(unittest.TestCase):
    def test_unknown_repository(self):
        with patch(MODULE+".preflight") as probe:
            self.assertEqual(readiness("Other/Repo", "wsl")["reason"], "repository_not_allowed")
            probe.assert_not_called()

    def test_valid_probe_without_profile(self):
        with patch(MODULE+".preflight", return_value={"passed":True,"production_enabled":False,"checks":dict.fromkeys(CHECKS,True)}):
            result=readiness(REPO,"wsl")
            self.assertTrue(result["containment_passed"])
            self.assertEqual(result["reason"],"no_accepted_profile")
            self.assertFalse(result["production_enabled"])

    def test_profile_not_authority(self):
        with patch(MODULE+".PRODUCTION_PROFILES",{REPO:object()}), patch(MODULE+".preflight",return_value={"passed":True,"production_enabled":False,"checks":dict.fromkeys(CHECKS,True)}):
            result=readiness(REPO,"wsl")
            self.assertEqual(result["reason"],"independent_isolation_not_established")
            self.assertEqual(result["state"],"disabled")
            self.assertFalse(result["production_enabled"])

    def test_malformed_evidence(self):
        for evidence in (None,{},{"passed":True,"production_enabled":False,"checks":{}},{"passed":True,"production_enabled":True,"checks":dict.fromkeys(CHECKS,True)},{"passed":True,"production_enabled":False,"checks":dict.fromkeys(CHECKS,1)}):
            with patch(MODULE+".preflight",return_value=evidence):
                result=readiness(REPO,"wsl")
                self.assertFalse(result["containment_passed"])
                self.assertFalse(result["production_enabled"])
                self.assertEqual(result["reason"],"containment_unverified")

    def test_probe_exception(self):
        with patch(MODULE+".preflight",side_effect=RuntimeError):
            self.assertEqual(readiness(REPO,"wsl")["reason"],"containment_unverified")
