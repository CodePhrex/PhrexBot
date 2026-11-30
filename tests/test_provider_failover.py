import unittest
from unittest.mock import Mock, patch
from adaptive_routing import ProviderChain, cloud_configuration

class ChainTests(unittest.TestCase):
    def setUp(self):
        self.first, self.second = Mock(), Mock()
        self.chain = ProviderChain([("groq", self.first), ("gemini", self.second)])
        self.metrics = patch("adaptive_routing.measure", side_effect=lambda name, call: call())
        self.metrics.start()
        self.addCleanup(self.metrics.stop)

    def test_failover(self):
        self.first.answer.side_effect = RuntimeError("unavailable")
        self.second.answer.return_value = "answer"
        self.assertEqual(self.chain.answer("hello", public_approved=True), "answer")

    def test_success_stops(self):
        self.chain.answer("hello", public_approved=True)
        self.second.answer.assert_not_called()

    def test_denial_stops(self):
        self.first.answer.side_effect = PermissionError()
        with self.assertRaises(PermissionError):
            self.chain.answer("hello", public_approved=True)
        self.second.answer.assert_not_called()

    def test_private(self):
        with self.assertRaises(PermissionError):
            self.chain.answer("repository status", public_approved=True)
        self.first.answer.assert_not_called()

    def test_explicit_order(self):
        with patch.dict("os.environ", {"PHREX_CLOUD_ENABLED":"true", "PHREX_CLOUD_PROVIDER":"auto", "PHREX_CLOUD_ORDER":"groq,gemini"}, clear=True), patch("adaptive_routing.single_provider", side_effect=[("ok",self.first),("missing",None)]):
            self.assertEqual(cloud_configuration()[1].engines, (("groq",self.first),))
        with patch.dict("os.environ", {"PHREX_CLOUD_ENABLED":"true", "PHREX_CLOUD_PROVIDER":"auto", "PHREX_CLOUD_ORDER":"groq,groq"}, clear=True):
            self.assertIsNone(cloud_configuration()[1])
