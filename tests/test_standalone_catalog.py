import unittest
from standalone_catalog import help_text, completions
from standalone_cli import natural_prompt, neural_command
from command_reference import GROUPS

class CatalogTests(unittest.TestCase):
    def test_reference_complete(self):
        text=help_text("help all",live=True)
        self.assertLessEqual(len(text),16000)
        for _,rows in GROUPS:
            for syntax,*_ in rows:
                self.assertIn(syntax,text)
        self.assertIn("require their authorized runtime",text)
    def test_search(self):
        self.assertIn("nexus neighbors",help_text("help search nexus"))
        self.assertIn("No matching",help_text("help search zzzz"))
    def test_reserved(self):
        for command in ("nexus link a b c confirm","providers benchmark","learn approve a confirm","experience history","help all"):
            self.assertIsNone(natural_prompt(command))
        self.assertEqual(natural_prompt("ask providers benchmark"),"providers benchmark")
        self.assertEqual(natural_prompt("Explain DNS"),"Explain DNS")
        self.assertEqual(neural_command("providers benchmark").status,"denied")
    def test_complete(self):
        self.assertIn("providers",completions("prov"))
        self.assertIn("/sessions",completions("/ses",live=True))
