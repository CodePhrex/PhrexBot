import unittest
from unittest.mock import Mock
from adaptive_routing import ProviderChain
from standalone_cloud_verification import CloudVerifier

class CloudProbeBudgetTests(unittest.TestCase):
    def setUp(self):
        self.identity=dict(user_id="admin",team_id="team",expected_team="team",administrators={"admin"})
        self.first=Mock()
        self.second=Mock()
        self.first.answer.return_value="Hello!"
        self.second.answer.return_value="Hello!"
        self.chain=ProviderChain([("groq",self.first),("gemini",self.second)])

    def test_no_cloud_chain_fallback(self):
        self.first.answer.side_effect=RuntimeError("unavailable")
        result=CloudVerifier(self.chain).verify(**self.identity)
        self.assertEqual(result.state,"inference unverified")
        self.first.answer.assert_called_once()
        self.second.answer.assert_not_called()

    def test_oversize_response_not_verified(self):
        self.first.answer.return_value="x"*12001
        self.assertEqual(CloudVerifier(self.first).verify(**self.identity).state,"inference unverified")

    def test_late_response_not_verified(self):
        clock=iter([0,46]).__next__
        self.assertEqual(CloudVerifier(self.first,clock=clock).verify(**self.identity).state,"inference unverified")

    def test_empty_chain_not_configured(self):
        self.assertEqual(CloudVerifier(ProviderChain([])).verify(**self.identity).state,"not configured")
