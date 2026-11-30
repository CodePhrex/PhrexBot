import unittest
from inference_telemetry import timing_summary

class TimingTests(unittest.TestCase):
    def test_loading(self):
        result = timing_summary(dict(load_duration=35000000000, eval_duration=1000000000, eval_count=10, prompt_eval_duration=200000000, message="secret"))
        self.assertEqual(result, "load 35000ms; loading overhead high; prompt 200ms; generation 1000ms; 10.0 tokens/s")
    def test_low(self):
        self.assertIn("overhead low", timing_summary(dict(load_duration=1000000)))
    def test_invalid(self):
        for value in (None, True, -1, "secret", 10**16):
            self.assertEqual(timing_summary(dict(load_duration=value)), "timing unavailable")
    def test_zero(self):
        self.assertNotIn("tokens/s", timing_summary(dict(load_duration=0, eval_duration=0, eval_count=1)))
