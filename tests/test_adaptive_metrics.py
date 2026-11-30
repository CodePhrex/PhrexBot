import unittest
from unittest.mock import patch
import adaptive_metrics as m

class MetricsTests(unittest.TestCase):
    def test_aggregate(self):
        with patch.object(m, "_stats", {"Neural Cloud":[0,0,0], "Neural Core":[0,0,0]}), patch.object(m,"_fallbacks",0), patch.object(m,"monotonic",side_effect=[0,1,2,4]):
            self.assertEqual(m.measure("Neural Cloud", lambda: "private"), "private")
            def fail(): raise RuntimeError("private")
            with self.assertRaises(RuntimeError): m.measure("Neural Cloud", fail)
            m.fallback()
            self.assertEqual(m.lines(), ["AI Neural Cloud: 1/2 completed; mean attempt 1500ms", "AI Neural Core: not tested", "AI cloud fallbacks: 1"])
