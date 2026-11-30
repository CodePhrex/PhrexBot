import unittest
from cloud_provider import PUBLIC_SYSTEM, completion_text

class CloudCompletionTests(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(completion_text({"message":{"content":"Gravity attracts masses."},"finish_reason":"stop"}), "Gravity attracts masses.")

    def test_truncated(self):
        answer = completion_text({"message":{"content":"Incomplete"},"finish_reason":"length"})
        self.assertIn("[Response reached the generation limit.]", answer)
        self.assertLessEqual(len(completion_text({"message":{"content":"x"*13000}})),12000)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            completion_text({"message":{"content":" "}})
        self.assertIn("complete sentences", PUBLIC_SYSTEM)
