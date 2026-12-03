import unittest
from log_stream import log_payload

class PlainOperationalLogsTests(unittest.TestCase):
    def test_single_line_without_decorative_blocks(self):
        line="2026-12-03 01:11:50,288 INFO Application runtime starting"
        for name in ("application.log","runtime.log"):
            with self.subTest(name=name):
                self.assertEqual(log_payload(name,line),{
                    "text":name+" | "+line,
                    "mrkdwn":False,"unfurl_links":False,"unfurl_media":False,
                })
