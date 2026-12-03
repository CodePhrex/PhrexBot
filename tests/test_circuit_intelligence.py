import unittest
from private_presentation import final_payload, circuit_final_payload
from ascii_presentation import connect, _literal

class CircuitIntelligenceTests(unittest.TestCase):
    def test_preserve_native_answer_and_metadata(self):
        answer="a"*12000
        original=final_payload(answer,"ac36185005fd",1.2)
        payload=circuit_final_payload(answer,"ac36185005fd",1.2)
        self.assertEqual(payload["blocks"][1:-2]+payload["blocks"][-1:],original["blocks"])
        self.assertEqual(payload["text"],answer)
        self.assertEqual(payload["response_type"],"ephemeral")
        self.assertIn("INTELLIGENCE RESPONSE",_literal(payload["blocks"][0]))
        self.assertIn("END OF TRANSMISSION",_literal(payload["blocks"][-2]))
        self.assertEqual(connect(payload),payload)
        self.assertLessEqual(len(payload["blocks"]),50)

    def test_retry_reference_preserved(self):
        answer="Retry: /phrex retry ac36185005fd"
        payload=circuit_final_payload(answer,"ac36185005fd",1.2)
        self.assertEqual(payload["text"],answer)
        self.assertIn(answer,str(payload["blocks"]))
        self.assertIn("Ref 05fd",str(payload["blocks"]))
