import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from cloud_diagnostic_worker import CloudDiagnosticWorker, VERIFY, RESULT

class InlineThread:
    def __init__(self, *, target, **kwargs):
        self.target = target
    def start(self):
        self.target()

class CloudDiagnosticWorkerTests(unittest.TestCase):
    def setUp(self):
        self.verifier = Mock()
        self.verifier.verify.return_value = SimpleNamespace(state="inference verified", elapsed_ms=12)
        self.worker = CloudDiagnosticWorker(self.verifier, expected_team="team",
            administrators={"admin", "other", "not-granted"},
            allowed_users={"admin", "other", "not-admin", "*"})
        self.respond = Mock()

    def call(self, command=VERIFY, user="admin", team="team"):
        self.worker.handle(command, user=user, team=team, respond=self.respond)
        self.assertEqual(self.respond.call_args.kwargs["response_type"], "ephemeral")
        return self.respond.call_args.kwargs["text"]

    def test_independent_grants_and_workspace(self):
        for user, team in [("not-granted","team"), ("not-admin","team"), ("admin","wrong"), ("*","team")]:
            self.assertIn("not authorized", self.call(user=user, team=team))
            self.assertIn("not authorized", self.call(RESULT, user=user, team=team))
        self.verifier.verify.assert_not_called()

    @patch("cloud_diagnostic_worker.Thread", InlineThread)
    def test_probe_and_owner_scoped_result(self):
        self.assertIn("inference verified", self.call())
        self.verifier.verify.assert_called_once_with(user_id="admin", team_id="team",
            expected_team="team", administrators=frozenset({"admin","other","not-granted"}))
        self.assertIn("12ms", self.call(RESULT))
        self.assertIn("No cloud diagnostic", self.call(RESULT, user="other"))
        self.assertEqual(self.verifier.verify.call_count, 1)

    def test_unknown_command_never_probes(self):
        self.assertIn("Use /phrex", self.call("health cloud arbitrary prompt"))
        self.verifier.verify.assert_not_called()

    @patch("cloud_diagnostic_worker.Thread")
    def test_single_flight_and_pending(self, thread):
        self.worker.handle(VERIFY, user="admin", team="team", respond=self.respond)
        self.assertIn("running", self.call(RESULT))
        self.assertIn("already running", self.call(user="other"))
        self.assertIn("No cloud diagnostic", self.call(RESULT, user="other"))
        self.verifier.verify.assert_not_called()
        thread.call_args.kwargs["target"]()
        self.assertIn("inference verified", self.call(RESULT))

    @patch("cloud_diagnostic_worker.Thread", InlineThread)
    def test_exception_sanitized(self):
        self.verifier.verify.side_effect = RuntimeError("private details")
        self.assertIn("inference unverified", self.call())
        self.assertNotIn("private details", self.call(RESULT))

    @patch("cloud_diagnostic_worker.Thread")
    def test_thread_start_failure_releases_slot(self, thread):
        thread.return_value.start.side_effect = RuntimeError("private details")
        self.assertIn("worker unavailable", self.call())
        self.assertIn("worker unavailable", self.call(RESULT))
        self.assertIn("worker unavailable", self.call(user="other"))
        self.verifier.verify.assert_not_called()
