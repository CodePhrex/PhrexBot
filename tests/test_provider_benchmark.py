import unittest
from unittest.mock import Mock, patch
from cloud_provider import GroqProvider
from provider_commands import provider_report

class BenchmarkTests(unittest.TestCase):
    def test_fixed_prompt(self):
        engine = Mock(spec=GroqProvider)
        engine.answer.return_value = "Hello!"
        with patch("provider_commands.measure", side_effect=lambda label, call: call()):
            result = provider_report("providers benchmark", user="U1", team="T1", expected_team="T1", administrators={"U1"}, cloud=engine)
        self.assertIn("Groq: response generated", result)
        engine.answer.assert_called_once_with("hello", public_approved=True, user_id="U1", team_id="T1", expected_team="T1", administrators={"U1"})
    def test_denied(self):
        engine = Mock(spec=GroqProvider)
        provider_report("providers benchmark", user="U2", team="T1", expected_team="T1", administrators={"U1"}, cloud=engine)
        engine.answer.assert_not_called()
    def test_disabled(self):
        self.assertIn("No eligible", provider_report("providers benchmark", user="U1", team="T1", expected_team="T1", administrators={"U1"}))
