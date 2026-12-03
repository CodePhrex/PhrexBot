import unittest
from ascii_presentation import connect_log, _literal
from circuit_presentation import WIDTH

class CircuitLogTests(unittest.TestCase):
    def test_long_log_is_framed(self):
        value="application.log | 2026-12-03 00:36:03,378 INFO Application runtime starting"
        result=connect_log(dict(text=value,mrkdwn=False))
        self.assertEqual(result["text"],value)
        self.assertFalse(result["mrkdwn"])
        rows=[line for block in result["blocks"] for line in _literal(block).splitlines()]
        for row in rows:
            if row.startswith(("| ","+")):
                self.assertEqual(len(row),WIDTH+2)
        self.assertTrue(any("Application runtime" in line for line in rows))

    def test_unicode_preserves_original(self):
        value="event: café"
        self.assertEqual(connect_log(dict(text=value))["text"],value)
