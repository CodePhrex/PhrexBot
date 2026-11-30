"""Offline acceptance checks; no Slack or provider calls."""
import unittest
from unittest.mock import patch
from bot import report, authorized
from command_reference import help_blocks, help_text
from execution_commands import execution_command
from provider_commands import provider_report
from diagnostic_commands import diagnostic_command

class CommandAcceptance(unittest.TestCase):
    def test_workspace_boundary(self):
        self.assertTrue(authorized({"team_id":"T","user_id":"U"}, "T", {"U"}))
        for body in ({}, {"team_id":"OTHER","user_id":"U"}, {"team_id":"T","user_id":"OTHER"}):
            self.assertFalse(authorized(body, "T", {"U"}))

    def test_project_reports(self):
        fixtures = {
            "status": [], "builds": {"workflow_runs":[{"conclusion":"success"}]},
            "progress":[{"sha":"abc123456789"}], "alerts":{"workflow_runs":[]},
            "approvals":[], "security":[]
        }
        for action, data in fixtures.items():
            with self.subTest(action=action), patch("bot.github", return_value=data):
                result = report(action+" demo", {"demo":"CodePhrex/Demo"}, "fixture")
                self.assertIn("demo:", result)
                self.assertIn("https://github.com/CodePhrex/Demo", result)
                self.assertNotIn("Data unavailable", result)

    def test_unknown_project_no_network(self):
        with patch("bot.github") as fetch:
            self.assertIn("Unknown project", report("status missing", {"demo":"CodePhrex/Demo"}, "fixture"))
            fetch.assert_not_called()

    def test_provider_admin_boundary(self):
        for suffix in ("", " health", " quota", " metrics", " timing", " benchmark", " dashboard"):
            self.assertEqual(provider_report("providers"+suffix, user="U", team="T", expected_team="T", administrators={"A"}), "Administrator access required.")

    def test_invalid_execution_and_diagnostics(self):
        from unittest.mock import Mock
        registry = Mock()
        self.assertIn("Usage:", execution_command(registry, "cancel abcd", {"team_id":"T","user_id":"U"}))
        registry.cancel.assert_not_called()
        for command in ("metrics 0", "performance 31", "history 7"):
            self.assertIn("Usage:", diagnostic_command(command, {"team_id":"T","user_id":"U"}))

    def test_help_payload(self):
        blocks = help_blocks()
        self.assertLessEqual(len(blocks), 50)
        self.assertIn("illustrative", help_text().lower())
        self.assertIn("/phrex providers benchmark", help_text())
