import unittest
from queue import Queue
from unittest.mock import Mock
from standalone_commands import CommandResult
from standalone_cloud_presentation import cloud_action, cloud_notice, cloud_status_rows, cloud_snapshot_worker
from standalone_catalog import reserved, completions


class CloudPresentationTests(unittest.TestCase):
    def test_exact_command_routing(self):
        for text in ("/cloud", "cloud", "/CLOUD  status", "cloud status"):
            self.assertEqual(cloud_action(text), "status")
            self.assertTrue(reserved(text))
        self.assertEqual(cloud_action("/cloud verify"), "verify")
        self.assertEqual(cloud_action("/cloud status secret"), "invalid")
        self.assertIsNone(cloud_action("explain clouds"))
        self.assertIn("/cloud", completions("/cl", live=True))

    def test_only_connected_status_uses_snapshot(self):
        self.assertIsNone(cloud_notice("status", connected=True))
        self.assertIsNotNone(cloud_notice("status", connected=False))
        for action in ("verify", "providers", "quota", "help", "invalid"):
            for connected in (False, True):
                self.assertIsNotNone(cloud_notice(action, connected=connected))

    def test_configured_is_not_verified(self):
        result = CommandResult("ok", "Runtime", "neutral",
            "Neural Cloud configuration: configured")
        rows = cloud_status_rows(result)
        self.assertIn(("NEURAL CLOUD", "│ Configuration: configured"), rows)
        self.assertIn(("WARNING", "│ Cloud inference: not verified by this snapshot"), rows)
        self.assertIn(("SYSTEM", "│ Observed inference latency: unavailable"), rows)
        self.assertFalse(any(role == "SUCCESS" for role, _ in rows))

    def test_reject_untrusted_or_ambiguous_result_text(self):
        for status, text in (
            ("denied", "Neural Cloud configuration: configured"),
            ("ok", "Neural Cloud configuration: inference verified"),
            ("ok", "Neural Cloud configuration: configured\nNeural Cloud configuration: disabled"),
            ("ok", "secret response"),
        ):
            rows = cloud_status_rows(CommandResult(status, "Runtime", "neutral", text))
            self.assertIn(("WARNING", "│ Configuration: unavailable"), rows)
            self.assertNotIn("secret response", repr(rows))
            self.assertFalse(any(role == "SUCCESS" for role, _ in rows))

    def test_worker_reads_existing_snapshot_once(self):
        result = CommandResult("ok", "Runtime", "neutral", "Neural Cloud configuration: disabled")
        client, events = Mock(return_value=result), Queue()
        cloud_snapshot_worker(client, events)
        client.assert_called_once_with()
        self.assertEqual(events.get_nowait(), ("cloud_result", result))
        self.assertIn(("SYSTEM", "│ Configuration: disabled"), cloud_status_rows(result))

    def test_worker_exception_is_unavailable(self):
        client, events = Mock(side_effect=RuntimeError("secret")), Queue()
        cloud_snapshot_worker(client, events)
        kind, result = events.get_nowait()
        self.assertEqual(kind, "cloud_result")
        self.assertEqual(result.status, "unavailable")
        self.assertNotIn("secret", repr(result))
