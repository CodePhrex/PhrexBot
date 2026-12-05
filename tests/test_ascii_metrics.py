import unittest
from ascii_metrics import metric_lines
from ascii_presentation import present

class AsciiMetricTests(unittest.TestCase):
    def test_resource_bar(self):
        self.assertIn("[##########..........] 50.0%",metric_lines("CPU: 50.0%"))
        self.assertIn("[....................] 0%",metric_lines("Memory: 0%"))
        self.assertIn("[####################] 100%",metric_lines("Storage: 100%"))
    def test_invalid_resource_no_bar(self):
        self.assertNotIn("[",metric_lines("CPU: 101%"))
        self.assertNotIn("[",metric_lines("CPU: unknown percent"))
    def test_exact_status(self):
        self.assertIn("[+] RUNNING",metric_lines("Windows service state: running"))
        self.assertIn("[?] UNKNOWN",metric_lines("CPU: unknown"))
        self.assertIn("partially verified; acceptance incomplete",metric_lines("Overall health: partially verified; acceptance incomplete"))
    def test_no_inferred_health(self):
        self.assertNotIn("HEALTHY",metric_lines("Overall health: partially verified; acceptance incomplete"))
    def test_health_integration(self):
        payload=dict(text="CPU: 50%",blocks=[
            {"type":"header","text":{"type":"plain_text","text":"PHREX | SYSTEM HEALTH"}},
            {"type":"section","text":{"type":"plain_text","text":"CPU: 50%"}}])
        result=present(payload)
        self.assertEqual(result["text"],payload["text"])
        self.assertIn("[##########..........] 50%",result["blocks"][2]["elements"][0]["elements"][0]["text"])
    def test_conversation_not_reclassified(self):
        result=present(dict(text="CPU: 50%"))
        self.assertNotIn("##########",result["blocks"][1]["elements"][0]["elements"][0]["text"])
