import unittest
from io import StringIO
from unittest.mock import patch
from standalone_cli import main
from standalone_chroma import role_line, user_prompt

class ChromaTests(unittest.TestCase):
    def test_role_identity(self):
        self.assertIn("YOU >",user_prompt(False))
        self.assertIn("PROCESSING |",role_line("PROCESSING","Working"))
        self.assertNotIn("\x1b",role_line("PHREX","Answer"))
        self.assertIn("\x1b[96m",role_line("PHREX","Answer",True))
        self.assertIn("\x1b[93m",role_line("PROCESSING","Working",True))

    def test_stream_order(self):
        with patch("standalone_cli.neural_core.stream_generate",return_value=(part for part in ["Hello"," world"])),patch("sys.stdout",new_callable=StringIO) as out:
            self.assertEqual(main(["--neural","--no-color","ask","test"]),0)
            text=out.getvalue()
            self.assertLess(text.index("PROCESSING |"),text.index("PHREX |"))
            self.assertLess(text.index("PHREX |"),text.index("Hello world"))
            self.assertLess(text.index("Hello world"),text.index("SUCCESS |"))
            self.assertNotIn("\x1b",text)
