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
        from standalone_chroma import local_timestamp, turn_header, relative_timestamp, clock_label
        from datetime import datetime
        import re
        self.assertRegex(local_timestamp(),r"^(?:[1-9]|1[0-2]):[0-5][0-9] (AM|PM)$")
        for hour,expected in ((0,"12:04 AM"),(8,"8:04 AM"),(12,"12:04 PM"),(20,"8:04 PM")):
            self.assertEqual(clock_label(datetime(2026,12,5,hour,4)),expected)
        with patch("standalone_chroma.local_timestamp",return_value="8:24 AM"):
            self.assertIn("[8:24 AM]",user_prompt())
            self.assertIn("PHREX | [8:24 AM | Now]",turn_header("PHREX","Answer",elapsed=0))
        for elapsed,expected in ((0,"Now"),(3,"A few seconds ago"),(9,"A few seconds ago"),(10,"10 seconds ago"),(60,"1 minute ago"),(120,"2 minutes ago"),(3600,"1 hour ago"),(86400,"Yesterday")):
            self.assertEqual(relative_timestamp(elapsed),expected)

    def test_split_fences(self):
        from standalone_chroma import ResponseStream
        out=[]
        stream=ResponseStream(out.append)
        fence=chr(96)*3
        for fragment in ("Intro\n",fence[:1],fence[1:]+"python\n","  print(1)\n",fence+"\n","Done"):
            stream.feed(fragment)
        stream.close()
        self.assertEqual("".join(out),"\u2502 Intro\n\u2502 "+fence+"python\n\u2502   print(1)\n\u2502 "+fence+"\n\u2502 Done")

    def test_colored_code_preserves_content_and_batches_output(self):
        from standalone_chroma import ResponseStream
        import re
        out=[]
        stream=ResponseStream(out.append,True)
        fence=chr(96)*3
        stream.feed(fence+"python\n")
        stream.feed("x"*1000)
        stream.feed("\n"+fence+"\n")
        stream.close()
        text=re.sub(r"\x1b\[[0-9;]*m","","".join(out))
        self.assertEqual(text,"\u2502 "+fence+"python\n\u2502 "+"x"*1000+"\n\u2502 "+fence+"\n")
        self.assertLess(len(out),20)
        self.assertIn("\x1b[96m"+"x"*1000,"".join(out))

    def test_command_roles_and_json(self):
        from standalone_cli import render
        from standalone_commands import CommandResult
        import json
        for status,tone,role in (("ok","neutral","SYSTEM"),("ok","operational","SYSTEM"),("unavailable","warning","WARNING"),("denied","critical","ERROR"),("invalid","warning","WARNING")):
            result=CommandResult(status,"Title","%s"%tone,"Body")
            output=render(result)
            self.assertIn(role+" |",output)
            self.assertIn("Body",output)
            self.assertEqual(json.loads(render(result,json_output=True)),{"status":status,"title":"Title","tone":tone,"text":"Body"})
