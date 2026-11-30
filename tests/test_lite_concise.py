import unittest
from intelligence import LITE_SYSTEM, generation_budget

class ConciseProfileTests(unittest.TestCase):
    def test_concise_without_hard_truncation(self):
        self.assertIn("25 words or fewer when sufficient", LITE_SYSTEM)
        self.assertIn("preserve essential qualifications", LITE_SYSTEM)
        self.assertEqual(generation_budget("what is quantum computing", True), 128)
        self.assertEqual(generation_budget("what is quantum computing", False), 256)
