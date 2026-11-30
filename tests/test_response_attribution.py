import os
import unittest
from unittest.mock import Mock, patch
from adaptive_routing import public_answer
from private_presentation import final_payload
from response_attribution import AttributedAnswer

class AttributionTests(unittest.TestCase):
    def test_cloud_and_fallback(self):
        cloud, local = Mock(), Mock()
        cloud.answer.return_value="cloud answer"
        local.answer.return_value="local answer"
        with patch.dict(os.environ,{"PHREX_NEURAL_LITE_ENABLED":"false"}):
            answer=public_answer(cloud,local,"what is gravity")
            self.assertEqual(answer.tier,"Neural Cloud")
            cloud.answer.side_effect=RuntimeError("unavailable")
            answer=public_answer(cloud,local,"what is gravity")
            self.assertEqual(answer,"local answer")
            self.assertEqual(answer.tier,"Neural Core")
    def test_presentation(self):
        payload=final_payload(AttributedAnswer("answer","Neural Core"),"12345678",1)
        self.assertEqual(payload["response_type"],"ephemeral")
        self.assertEqual(payload["blocks"][-1]["elements"][0]["text"],"Neural Core | Ref 5678 | Elapsed: 1.0s")
        plain=final_payload("error","12345678",1)
        self.assertEqual(plain["blocks"][-1]["elements"][0]["text"],"Ref 5678 | Elapsed: 1.0s")
        with self.assertRaises(ValueError):
            AttributedAnswer("answer","untrusted")
