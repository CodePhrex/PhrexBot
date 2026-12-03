import unittest
from ascii_presentation import connect, _literal

class CircuitErrorTests(unittest.TestCase):
    def test_known_errors(self):
        for value,title in [
            ("Not authorized.","ACCESS DENIED"),
            ("Administrator access required.","ACCESS DENIED"),
            ("Retry unavailable.","REQUEST UNAVAILABLE"),
            ("Conversational intelligence is not configured.","CONFIGURATION REQUIRED"),
        ]:
            with self.subTest(value=value):
                result=connect(dict(text=value,response_type="ephemeral"))
                self.assertEqual(result["text"],value)
                self.assertEqual(result["response_type"],"ephemeral")
                self.assertIn(title,"\n".join(map(_literal,result["blocks"])))

    def test_no_speculative_classification(self):
        result=connect(dict(text="The phrase Not authorized. was discussed."))
        self.assertNotIn("ACCESS DENIED","\n".join(map(_literal,result["blocks"])))

    def test_idempotence(self):
        result=connect(dict(text="Retry unavailable.",response_type="ephemeral"))
        self.assertEqual(connect(result),result)
