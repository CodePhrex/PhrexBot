import json
import unittest
from io import StringIO
from unittest.mock import patch
from standalone_cli import main,natural_prompt
from standalone_neural_core import MODEL,DIGEST,CoreUnavailable,stream_generate

class StreamingTests(unittest.TestCase):
    def test_stream_frames(self):
        with patch("standalone_neural_core.requests.Session") as factory:
            session=factory.return_value.__enter__.return_value
            tags=session.request.return_value.__enter__.return_value
            tags.status_code=200
            inventory=json.dumps({"models":[{"name":MODEL,"digest":DIGEST}]}).encode()
            frames=b"".join(json.dumps({"model":MODEL,"response":text,"done":done}).encode()+b"\n" for text,done in [("Hello ",False),("world",True)])
            tags.iter_content.side_effect=[[inventory],[frames[:25],frames[25:]]]
            self.assertEqual(list(stream_generate("test")),["Hello ","world"])
            self.assertEqual(session.request.call_args.kwargs["json"]["keep_alive"],"2m")
            self.assertTrue(session.request.call_args.kwargs["json"]["stream"])

    def test_partial_failure(self):
        with patch("standalone_cli.neural_core.stream_generate") as stream,patch("sys.stdout",new_callable=StringIO) as out:
            def broken(*a,**k):
                yield "Partial"
                raise CoreUnavailable("private")
            stream.side_effect=broken
            self.assertEqual(main(["--neural","Explain","DNS"]),1)
            self.assertIn("Partial",out.getvalue())
            self.assertIn("incomplete",out.getvalue())
            self.assertNotIn("private",out.getvalue().split("incomplete")[-1])

    def test_natural_input_and_reserved_commands(self):
        self.assertEqual(natural_prompt("Explain DNS"),"Explain DNS")
        self.assertEqual(natural_prompt("ask Preserve Case"),"Preserve Case")
        for command in ("status","status phrexbot","repair now","/exec","help","model","ask"):
            self.assertIsNone(natural_prompt(command))

    def test_stream_cli(self):
        with patch("standalone_cli.neural_core.stream_generate",return_value=(x for x in ["One ","two"])) as stream,patch("sys.stdout",new_callable=StringIO) as out:
            self.assertEqual(main(["--neural","--tokens","64","Explain","DNS"]),0)
            self.assertEqual(stream.call_args.args,("Explain DNS",))
            self.assertEqual(stream.call_args.kwargs["num_predict"],64)
            self.assertEqual(stream.call_args.kwargs["keep_alive"],"2m")
            self.assertIn("First response",out.getvalue())
            self.assertIn("One two",out.getvalue())
            self.assertIn("Complete",out.getvalue())
