import unittest
from health_blocks import health_blocks

class HealthBlocksTests(unittest.TestCase):
    def test_sections(self):
        report = "PHREX | SYSTEM HEALTH\nOverall health: partial\nMemory: 94.8%\nAI inference: not tested\nGitHub connectivity: responsive"
        blocks = health_blocks(report)
        sections = [b["text"]["text"] for b in blocks if b["type"] == "section"]
        self.assertEqual(len(sections), 4)
        self.assertIn("Memory: 94.8%", sections[1])
        self.assertTrue(all(b["text"]["type"] == "plain_text" for b in blocks if "text" in b))
    def test_bounds(self):
        blocks = health_blocks("header\n" + "Memory: " + "x" * 5000)
        self.assertLessEqual(len(blocks), 50)
        self.assertTrue(all(len(b["text"]["text"]) <= 3000 for b in blocks if "text" in b))
