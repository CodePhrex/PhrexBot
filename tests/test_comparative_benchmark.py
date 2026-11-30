import unittest
from unittest.mock import Mock
from comparative_benchmark import benchmark, PROMPTS

class BenchmarkTests(unittest.TestCase):
    def test_approval(self):
        engine=Mock()
        with self.assertRaises(PermissionError):
            benchmark({"test":engine})
        engine.assert_not_called()
    def test_results(self):
        engine=Mock(side_effect=["secret",RuntimeError("secret"),"", "ok","ok"])
        result=benchmark({"test":engine},approved=True,clock=lambda:1)
        self.assertEqual(result["test"]["successes"],3)
        self.assertEqual(result["test"]["median_success_ms"],0)
        self.assertEqual(engine.call_count,len(PROMPTS))
        self.assertNotIn("secret",str(result))
