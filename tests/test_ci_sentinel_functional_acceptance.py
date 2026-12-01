import unittest
from unittest.mock import patch
from ci_sentinel_functional_acceptance import acceptance,check_profile_policy

class FunctionalAcceptanceTests(unittest.TestCase):
    def test_real_profile_policy(self):
        results=check_profile_policy()
        self.assertEqual(len(results),11)
        self.assertTrue(all(v is True for v in results.values()))

    def test_success(self):
        result=acceptance()
        self.assertTrue(result["passed"])
        self.assertFalse(result["production_enabled"])

    def test_policy_regression(self):
        with patch("ci_sentinel_functional_acceptance.select_profile",return_value=None):
            result=acceptance()
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["exact_profile"])

    def test_production_activation_rejected(self):
        with patch("ci_sentinel_functional_acceptance.PRODUCTION_PROFILES",{"unexpected":object()}):
            self.assertFalse(acceptance()["passed"])

    def test_exception_fails_closed(self):
        with patch("ci_sentinel_functional_acceptance.check_profile_policy",side_effect=RuntimeError):
            self.assertEqual(acceptance(),{"passed":False,"checks":{},"production_enabled":False})
