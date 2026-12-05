import unittest
from ci_sentinel_slack_worker import notification_blocks

class SentinelCircuitTests(unittest.TestCase):
    def test_original_evidence(self):
        source="Repair blocked by policy\nCodePhrex/PhrexBot | run 123 | attempt 1"
        blocks=notification_blocks(source)
        rendered="\n".join(b["elements"][0]["elements"][0]["text"] for b in blocks)
        for line in source.splitlines():
            self.assertIn(line,rendered)
        self.assertIn("https://codephrex.com",rendered)
        self.assertIn("END OF TRANSMISSION",rendered)
    def test_bounded_blocks(self):
        blocks=notification_blocks("\n".join("Observation "+str(i) for i in range(100)))
        self.assertTrue(blocks)
        self.assertLessEqual(len(blocks),50)
        for block in blocks:
            self.assertLessEqual(len(block["elements"][0]["elements"][0]["text"]),2800)
    def test_oversized_line_fallback(self):
        self.assertEqual(notification_blocks("A"*1801),[])
    def test_literal_mentions(self):
        blocks=notification_blocks("<!channel> <@U123>")
        self.assertEqual(blocks[0]["type"],"rich_text")
        self.assertIn("<!channel> <@U123>", "\n".join(b["elements"][0]["elements"][0]["text"] for b in blocks))
