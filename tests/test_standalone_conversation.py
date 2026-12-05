import json
import unittest
from io import StringIO
from unittest.mock import patch
from standalone_conversation import Conversation
from standalone_neural_core import MODEL,DIGEST,stream_generate,CoreUnavailable
from standalone_cli import main

class ConversationTests(unittest.TestCase):
    def test_bounded_and_isolated(self):
        c=Conversation()
        for i in range(7):
            c.remember("question "+str(i),"answer "+str(i))
        messages=c.messages("followup")
        self.assertEqual(len(messages),9)
        self.assertEqual(messages[0]["content"],"question 3")
        self.assertEqual(Conversation().messages("followup"),[{"role":"user","content":"followup"}])
        c.clear()
        self.assertEqual(len(c.messages("followup")),1)

    def test_budget(self):
        c=Conversation()
        for i in range(4):
            c.remember("q"*2000,"a"*4000)
        messages=c.messages("x"*2000)
        self.assertLessEqual(sum(len(m["content"]) for m in messages),4000)

    def test_chat_transport(self):
        c=Conversation()
        c.remember("Name is Ada","Understood")
        with patch("standalone_neural_core.requests.Session") as factory:
            session=factory.return_value.__enter__.return_value
            response=session.request.return_value.__enter__.return_value
            response.status_code=200
            inventory=json.dumps({"models":[{"name":MODEL,"digest":DIGEST}]}).encode()
            frame=json.dumps({"model":MODEL,"done":True,"message":{"role":"assistant","content":"Ada"}}).encode()+b"\n"
            response.iter_content.side_effect=[[inventory],[frame]]
            self.assertEqual(list(stream_generate("Name?",conversation=c)),["Ada"])
            args,kwargs=session.request.call_args
            self.assertTrue(args[1].endswith("/api/chat"))
            self.assertEqual(kwargs["json"]["messages"],c.messages("Name?"))
            self.assertNotIn("tools",kwargs["json"])

    def test_interactive_clear_and_failed_turn(self):
        seen=[]
        def stream(prompt,**kwargs):
            c=kwargs["conversation"]
            seen.append(c.messages(prompt))
            if prompt=="fail":
                yield "partial"
                raise CoreUnavailable("failure")
            yield "answer"
        with patch("standalone_cli.neural_core.stream_generate",side_effect=stream),patch("builtins.input",side_effect=["first","second","fail","third","clear","fourth","exit"]),patch("sys.stdout",new_callable=StringIO) as out:
            self.assertEqual(main(["--neural"]),0)
        self.assertEqual(len(seen[0]),1)
        self.assertEqual(len(seen[1]),3)
        self.assertNotIn("fail",[m["content"] for m in seen[3]])
        self.assertEqual(len(seen[4]),1)
        self.assertIn("Conversation context cleared",out.getvalue())
