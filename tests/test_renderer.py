import unittest
from renderer import blocks
from brand import TAGLINE

class RendererTests(unittest.TestCase):
    def test_brand_and_divider(self):
        result = blocks('Example')
        self.assertEqual(result[0]['type'], 'header')
        self.assertEqual(result[1]['type'], 'divider')
        self.assertIn(TAGLINE, result[-1]['elements'][0]['text'])

    def test_repository_button(self):
        result = blocks('demo: success | https://github.com/CodePhrex/Demo')
        self.assertEqual(result[2]['accessory']['url'], 'https://github.com/CodePhrex/Demo')

    def test_block_limit(self):
        self.assertLessEqual(len(blocks('\n'.join(['row'] * 100))), 50)

    def test_digest_circuit_preserves_navigation(self):
        result=blocks('demo: Latest workflow: success; no open PRs | https://github.com/CodePhrex/Demo','digest')
        self.assertEqual(result[0]["type"],"header")
        self.assertEqual(result[1]["type"],"divider")
        self.assertIn("EXECUTIVE DIGEST",str(result[2]))
        self.assertIn("END OF TRANSMISSION",str(result[-3]))
        self.assertEqual(result[-2]["type"],"context")
        self.assertEqual(result[-1]["type"],"context")
        self.assertTrue(any("accessory" in b and b["accessory"]["url"].startswith("https://github.com/CodePhrex/Demo") for b in result))
        self.assertTrue(any("Read-only snapshot" in str(b) for b in result))

    def test_digest_block_budget(self):
        result=blocks("\n".join(["demo: Latest workflow: success; no open PRs | https://github.com/CodePhrex/Demo"]*100),"digest")
        self.assertLessEqual(len(result),50)
