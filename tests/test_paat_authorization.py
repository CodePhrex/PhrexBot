import unittest
from unittest.mock import Mock, patch
from execution_commands import execution_command
from diagnostic_commands import diagnostic_command
from provider_commands import provider_report

class AuthorizationAcceptance(unittest.TestCase):
    def test_cancel_ownership_forwarded(self):
        registry = Mock()
        registry.cancel.side_effect = PermissionError
        result = execution_command(registry, "cancel abcdef123456", {"team_id":"T","user_id":"U"})
        self.assertEqual(result, "Request unavailable.")
        registry.cancel.assert_called_once_with("abcdef123456","T","U")

    def test_missing_identity_no_registry_access(self):
        for body in ({}, {"team_id":"T"}, {"user_id":"U"}):
            registry = Mock()
            self.assertEqual(execution_command(registry,"queue",body),"Not authorized.")
            self.assertEqual(registry.mock_calls, [])

    def test_provider_denials_before_benchmark(self):
        with patch("provider_commands.benchmark") as benchmark:
            for team,user,expected,admins in (
                ("X","A","T",{"A"}), ("T","U","T",{"A"}),
                ("T","*","T",{"*"}), ("T","A",None,{"A"})):
                self.assertEqual(provider_report("providers benchmark",user=user,team=team,expected_team=expected,administrators=admins,cloud=Mock()),"Administrator access required.")
            benchmark.assert_not_called()

    def test_diagnostic_denials_before_storage(self):
        with patch("diagnostic_commands.data_root") as root:
            for body in ({}, {"team_id":"T","user_id":"*"}, {"team_id":"*","user_id":"U"}):
                self.assertEqual(diagnostic_command("history",body),"Not authorized.")
            root.assert_not_called()
