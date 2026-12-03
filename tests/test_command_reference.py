import unittest
from html import unescape
from command_reference import GROUPS, help_text, help_blocks, panels, WIDTH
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
                for value in (purpose, output):
                    normalized=" ".join(line[2:-2].strip() for p in panels() for line in p.splitlines() if line.startswith("| "))
                    self.assertIn(value, normalized)
        self.assertIn('/phrex providers benchmark', text)
        self.assertIn('12-character', text)

    def test_slack_limits(self):
        blocks=help_blocks()
        self.assertLessEqual(len(blocks),50)
        chunks=[]
        for block in blocks:
            self.assertEqual(block["type"],"rich_text")
            text=block["elements"][0]["elements"][0]["text"]
            self.assertLessEqual(len(text),2800)
            chunks.append(text)
        joined="\n".join(chunks)
        self.assertIn("END OF TRANSMISSION",joined)
        for title,rows in GROUPS:
            for syntax,purpose,example,output in rows:
                self.assertIn("/phrex "+syntax,joined)
        self.assertIn("https://codephrex.com",joined)

    def test_ascii_panel_alignment(self):
        for p in panels():
            for line in p.splitlines():
                self.assertEqual(len(line),WIDTH+2)
                self.assertIn(line[0],"+|")
                self.assertEqual(line[0],line[-1])
