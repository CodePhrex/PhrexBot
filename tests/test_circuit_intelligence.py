import unittest
from private_presentation import final_payload, circuit_final_payload

class CircuitIntelligenceTests(unittest.TestCase):
    def test_preserve_native_answer_and_metadata(self):
        answer="a"*12000
        original=final_payload(answer,"ac36185005fd",1.2)
        payload=circuit_final_payload(answer,"ac36185005fd",1.2)
        self.assertEqual(payload["blocks"],original["blocks"])
        self.assertEqual(payload["text"],answer)
        self.assertEqual(payload["response_type"],"ephemeral")
        self.assertNotIn("END OF TRANSMISSION",str(payload["blocks"]))
        self.assertNotIn("https://codephrex.com",str(payload["blocks"]))
        self.assertLessEqual(len(payload["blocks"]),50)

    def test_retry_reference_preserved(self):
        answer="Retry: /phrex retry ac36185005fd"
        payload=circuit_final_payload(answer,"ac36185005fd",1.2)
        self.assertEqual(payload["text"],answer)
        self.assertIn(answer,str(payload["blocks"]))
        self.assertIn("Ref 05fd",str(payload["blocks"]))
