import unittest
from unittest.mock import Mock, patch
from datetime import datetime
from command_audit import CommandAudit, classify, identifier

class CommandAuditTests(unittest.TestCase):
    def test_classification_never_records_unrestricted_content(self):
        self.assertEqual(classify("status lab", {"lab": "CodePhrex/DroidLab"}), ("status", {"project": "lab"}))
        self.assertEqual(classify("status secret-token", {}), ("status", {}))
        self.assertEqual(classify("my password is secret", {}), ("conversation", {}))
        self.assertEqual(classify("providers benchmark", {}), ("providers", {"mode": "benchmark"}))
        self.assertIsNone(identifier("U123\nforged"))
    @patch("command_audit.write_event")
    def test_identity_and_lifecycle(self, write):
        trace = CommandAudit({"user_id":"U123","team_id":"T123","text":"status lab","token":"secret"}, {"lab":"CodePhrex/DroidLab"}, True, True)
        target = Mock(return_value="ok")
        self.assertEqual(trace.delivery(target, "slack_response_delivered")(text="private answer"), "ok")
        records = [call.args[0] for call in write.call_args_list]
        self.assertEqual([r["event"] for r in records], ["command_received","workspace_authorization_granted","slack_response_delivered"])
        self.assertTrue(all(r["request_id"] == trace.request_id and r["actor_id"] == "U123" for r in records))
        self.assertTrue(all(datetime.fromisoformat(r["timestamp"]).utcoffset().total_seconds() == 0 for r in records))
        self.assertNotIn("secret", str(records))
        self.assertNotIn("private answer", str(records))
    @patch("command_audit.write_event")
    def test_denial_and_delivery_failure(self, write):
        trace = CommandAudit({"user_id":"U123","text":"retry abcdef123456"}, {}, False, True)
        with self.assertRaises(RuntimeError):
            trace.delivery(Mock(side_effect=RuntimeError("secret")), "slack_response_delivered")()
        records = [call.args[0] for call in write.call_args_list]
        self.assertEqual(records[1]["event"], "workspace_authorization_denied")
        self.assertEqual(records[-1]["event"], "slack_response_delivered_failed")
        self.assertEqual(records[0]["role"], "unauthorized")
        self.assertEqual(records[0]["arguments"], {})
        self.assertNotIn("secret", str(records))
