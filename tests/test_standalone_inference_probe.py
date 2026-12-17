import unittest
from types import SimpleNamespace
from standalone_session_status import inference_probe,compact_rows

class ProbeTests(unittest.TestCase):
    def test_success(self):
        def generate(prompt,**kw):
            self.assertNotIn("conversation",kw)
            self.assertEqual(kw["num_predict"],32)
            yield "READY"
            kw["stats"].capture({"eval_count":2,"eval_duration":1000000000})
        role,text=inference_probe(SimpleNamespace(stream_generate=generate))
        self.assertEqual(role,"SUCCESS")
        self.assertIn("2.0 tokens/s",text)
    def test_invalid(self):
        role,text=inference_probe(SimpleNamespace(stream_generate=lambda *a,**k:iter(["unexpected"])))
        self.assertEqual(role,"WARNING")
        self.assertNotIn("unexpected",text.replace("unexpected response",""))
    def test_error(self):
        def generate(*a,**k): raise RuntimeError("secret")
        self.assertNotIn("secret",inference_probe(SimpleNamespace(stream_generate=generate))[1])
    def test_compact(self):
        rows=compact_rows([("SUCCESS","A long component status"),("SYSTEM","Next")],12)
        self.assertTrue(all(len(text)<=12 for _,text in rows))
        self.assertEqual(rows[-1],("SYSTEM","Next"))
