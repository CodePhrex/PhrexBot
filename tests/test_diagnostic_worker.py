import unittest
from unittest.mock import patch, Mock
import diagnostic_worker as worker

class DiagnosticWorkerTests(unittest.TestCase):
    def setUp(self):
        self.identity = dict(user="U", team="T", expected_team="T", administrators={"U","V"}, model="local")
        self.respond = Mock()
        for name, value in (("_active", None), ("_started", None), ("_results", {})):
            p = patch.object(worker, name, value)
            p.start()
            self.addCleanup(p.stop)

    def call(self, command="health inference", **changes):
        worker.handle(command, **(self.identity | changes), respond=self.respond)

    @patch("diagnostic_worker.probe", return_value="AI inference: unavailable")
    @patch("diagnostic_worker.Thread")
    def test_delivery_failure_retrievable(self, thread, probe):
        self.respond.side_effect = RuntimeError("delivery")
        self.call()
        thread.call_args.kwargs["target"]()
        self.respond.side_effect = None
        self.call("health inference result")
        self.assertIn("AI inference: unavailable", self.respond.call_args.kwargs["text"])
        self.call("health inference result", user="V")
        self.assertIn("No diagnostic result", self.respond.call_args.kwargs["text"])

    @patch("diagnostic_worker.Thread")
    def test_single_flight_and_denial(self, thread):
        self.call()
        self.call()
        self.assertIn("already running", self.respond.call_args.kwargs["text"])
        self.call(user="X")
        self.assertIn("Administrator access required", self.respond.call_args.kwargs["text"])
        thread.assert_called_once()

    @patch("diagnostic_worker.Thread")
    def test_running_elapsed_and_no_inline_delivery(self, thread):
        self.call()
        self.respond.assert_not_called()
        self.call("health inference result")
        self.assertIn("Elapsed", self.respond.call_args.kwargs["text"])
        self.assertIn("completion not yet confirmed", self.respond.call_args.kwargs["text"])
