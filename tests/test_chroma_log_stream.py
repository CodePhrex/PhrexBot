import unittest
from log_stream import log_payload
from chroma import COLORS

class ChromaLogTests(unittest.TestCase):
    def test_semantic_events(self):
        for level, message, tone in (
            ("INFO","authorized command received","operational"),
            ("INFO","command denied","critical"),
            ("INFO","Application runtime starting","transition"),
            ("INFO","Application runtime stopped","transition"),
            ("INFO","Runtime exited with code 0","transition"),
            ("INFO","Runtime exited with code -1","critical"),
            ("WARNING","natural intelligence unavailable","warning"),
            ("ERROR","Application runtime failed","critical"),
        ):
            with self.subTest(message=message):
                line = "2026-12-04 17:00:00,000 " + level + " " + message
                payload = log_payload("application.log",line)
                self.assertEqual(payload["text"],"application.log | "+line)
                self.assertEqual(payload["attachments"][0]["color"],COLORS[tone])
                self.assertEqual(payload["attachments"][0]["blocks"][1]["text"]["text"],message)
                self.assertFalse(payload["mrkdwn"])
                self.assertFalse(payload["unfurl_links"])
                self.assertFalse(payload["unfurl_media"])

    def test_unapproved_records_rejected_at_render_boundary(self):
        prefix = "2026-12-04 17:00:00,000 INFO "
        for name,line in (
            ("audit.jsonl",prefix+"authorized command received"),
            ("application.log",prefix+"token=secret"),
            ("runtime.log",prefix+"Runtime launch requested secret"),
            ("runtime.log","malformed"),
        ):
            with self.assertRaises(ValueError):
                log_payload(name,line)
