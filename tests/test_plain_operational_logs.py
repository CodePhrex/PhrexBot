import unittest
from log_stream import log_payload

class OperationalLogsPresentationTests(unittest.TestCase):
    def test_original_fallback_and_native_accent(self):
        line="2026-12-03 01:11:50,288 INFO Application runtime starting"
        for name in ("application.log","runtime.log"):
            with self.subTest(name=name):
                payload = log_payload(name,line)
                self.assertEqual({k:v for k,v in payload.items() if k != "attachments"},{
                    "text":name+" | "+line,
                    "mrkdwn":False,"unfurl_links":False,"unfurl_media":False,
                })
                self.assertEqual(len(payload["attachments"]),1)
                attachment = payload["attachments"][0]
                self.assertEqual(attachment["color"],"#F97316")
                self.assertEqual(attachment["blocks"],[
                    {"type":"context","elements":[{"type":"plain_text","text":"🟠 Transition"}]},
                    {"type":"section","text":{"type":"plain_text","text":"Application runtime starting"}},
                    {"type":"context","elements":[{"type":"plain_text","text":"2026-12-03 01:11:50,288 | INFO | "+name}]},
                ])
