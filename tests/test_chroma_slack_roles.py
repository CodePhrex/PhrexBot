import unittest
from chroma import COLORS
from private_presentation import circuit_final_payload, processing_payload
from response_attribution import AttributedAnswer

class SlackRolesTests(unittest.TestCase):
    def test_provider_identity(self):
        for tier,tone in (("Neural Core","neural"),("Neural Cloud","cloud"),("Neural Lite","operational")):
            p=circuit_final_payload(AttributedAnswer("Plain answer",tier),"abcdef",1)
            self.assertEqual(p["attachments"][0]["color"],COLORS[tone])
            self.assertEqual(p["response_type"],"ephemeral")
            self.assertIn(tier,str(p["attachments"]))
            self.assertEqual(p["text"],"Plain answer")

    def test_processing_private_and_literal(self):
        p=processing_payload("Neural Cloud | <!channel>","abcdef")
        self.assertEqual(p["attachments"][0]["color"],COLORS["processing"])
        self.assertEqual(p["response_type"],"ephemeral")
        self.assertIn("&lt;!channel&gt;",p["text"])
        self.assertIn("PROCESSING",str(p["attachments"]))
        self.assertFalse(p["unfurl_links"])

    def test_rich_provider_header_preserved(self):
        p=circuit_final_payload(AttributedAnswer("# Heading\nBody","Neural Cloud"),"abcdef",1)
        self.assertIn("Neural Cloud",str(p["blocks"]))
        self.assertEqual(p["response_type"],"ephemeral")
