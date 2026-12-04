import unittest
from unittest.mock import patch
import requests
from provider_audit import audit_scope, attempt, emit, model_selected
from command_audit import CommandAudit
from audit_categories import categories
from audit_viewer import render

class ProviderAuditTests(unittest.TestCase):
    def test_scope_success_and_reset(self):
        records = []
        def sink(event, **fields):
            records.append((event, fields))
        with audit_scope(sink):
            self.assertEqual(attempt("Operational Intelligence", lambda: "private result"), "private result")
            model_selected("llama3.2:latest", True)
        emit("provider_fallback", engine="Neural Core")
        self.assertEqual([r[0] for r in records], ["provider_attempt_started", "provider_attempt_completed", "provider_model_selected"])
        self.assertNotIn("private result", str(records))
        self.assertGreaterEqual(records[1][1]["duration_ms"], 0)

    @patch("command_audit.write_event")
    def test_correlated_failure(self, write):
        trace = CommandAudit({"user_id":"U123","team_id":"T123","text":"private question"}, {}, True, True)
        def fail():
            raise requests.exceptions.Timeout("SECRET")
        with audit_scope(trace.emit):
            with self.assertRaises(requests.exceptions.Timeout):
                attempt("Neural Core", fail)
            emit("provider_fallback", engine="Neural Core", raw_prompt="SECRET")
        records = [c.args[0] for c in write.call_args_list]
        self.assertEqual(records[-2]["failure_code"], "timeout")
        self.assertEqual(records[-2]["request_id"], trace.request_id)
        self.assertNotIn("SECRET", str(records))
        self.assertIn("engine=Neural Core", render(records[-2], utc=True))
        self.assertIn("failure_code=timeout", render(records[-2], utc=True))
        self.assertEqual(categories("provider_attempt_failed"), ("commands","intelligence","performance","errors"))

    def test_sink_failure_does_not_change_result(self):
        def broken(*args, **kwargs):
            raise OSError("unavailable")
        with audit_scope(broken):
            self.assertEqual(attempt("Neural Core", lambda: 42), 42)
