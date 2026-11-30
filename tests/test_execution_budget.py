import unittest
from unittest.mock import Mock, patch
from adaptive_routing import ProviderChain

class ExecutionBudgetTests(unittest.TestCase):
    def test_expired_budget_stops_failover(self):
        first, second = Mock(), Mock()
        first.answer.side_effect = RuntimeError("unavailable")
        chain = ProviderChain([("groq",first),("gemini",second)])
        with patch("adaptive_routing.monotonic", side_effect=[0,0,46]), patch("adaptive_routing.measure", side_effect=lambda label, call: call()):
            with self.assertRaises(RuntimeError):
                chain.answer("hello", public_approved=True)
        first.answer.assert_called_once()
        second.answer.assert_not_called()
    def test_budget_allows_failover(self):
        first, second = Mock(), Mock()
        first.answer.side_effect = RuntimeError("unavailable")
        second.answer.return_value = "hello"
        with patch("adaptive_routing.monotonic", return_value=0), patch("adaptive_routing.measure", side_effect=lambda label, call: call()):
            self.assertEqual(ProviderChain([("groq",first),("gemini",second)]).answer("hello",public_approved=True),"hello")
