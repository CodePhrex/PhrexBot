import unittest
from command_reference import GROUPS, help_text, help_blocks
from bot import HELP

class CommandReferenceTests(unittest.TestCase):
    def test_complete_reference(self):
        text = help_text()
        self.assertEqual(HELP, text)
        for title, rows in GROUPS:
            self.assertIn(title, text)
            for syntax, purpose, example, output in rows:
                self.assertIn('/phrex ' + syntax, text)
                self.assertIn('Example: /phrex ' + example, text)
                self.assertIn('Expected: ' + output, text)
        self.assertIn('/phrex providers benchmark', text)
        self.assertIn('12-character', text)

    def test_slack_limits(self):
        blocks = help_blocks()
        self.assertLessEqual(len(blocks), 50)
        self.assertEqual(sum(b['type']=='section' for b in blocks), 1 + sum(len(rows) for _, rows in GROUPS))
        for block in blocks:
            if 'text' in block:
                self.assertEqual(block['text']['type'], 'plain_text')
                self.assertLessEqual(len(block['text']['text']), 150 if block['type']=='header' else 3000)
