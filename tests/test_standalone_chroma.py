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

    def test_transient_processing_cleanup(self):
        from standalone_chroma import ProcessingDisplay
        events=[]
        progress=ProcessingDisplay(events.append,True)
        progress.update("Waiting")
        progress.update("Still waiting")
        progress.close()
        progress.close()
        self.assertEqual(len(events),3)
        self.assertEqual(events[-1],"\r\x1b[2K")
        self.assertTrue(all(e.startswith("\r\x1b[2K") for e in events))

    def test_plain_processing(self):
        from standalone_chroma import ProcessingDisplay
        events=[]
        progress=ProcessingDisplay(events.append)
        progress.update("Waiting")
        progress.close()
        self.assertEqual(len(events),1)
        self.assertTrue(events[0].endswith("\n"))
        self.assertNotIn("\x1b",events[0])

    def test_timestamped_turn(self):
        from standalone_chroma import local_timestamp, turn_header
        from datetime import datetime
        stamp=datetime.fromisoformat(local_timestamp())
        self.assertIsNotNone(stamp.utcoffset())
        with patch("standalone_chroma.local_timestamp",return_value="2026-12-05T08:00:00-05:00"):
            self.assertIn("[2026-12-05T08:00:00-05:00]",user_prompt())
            self.assertIn("PHREX | [2026-12-05T08:00:00-05:00]",turn_header("PHREX","Answer"))
