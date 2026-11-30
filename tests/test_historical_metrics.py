import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from historical_metrics import History
import adaptive_metrics

class HistoryTests(unittest.TestCase):
    def test_persistence_and_percentiles(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"history.db"
            for i in range(1,21):
                History(path).record("Groq", i != 20, i*10)
            row = History(path).summary()["Groq"]
            self.assertEqual(row, dict(attempts=20, successes=19, mean_ms=105, median_ms=105, p95_ms=190))

    def test_retention(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"history.db"
            History(path, lambda: 100).record("Groq", True, 1)
            h = History(path, lambda: 31*86400)
            h.record("Neural Core", False, 2)
            self.assertEqual(set(h.summary(30)), {"Neural Core"})

    def test_invalid(self):
        with self.assertRaises(ValueError):
            History("unused").record("private text", True, 1)

    def test_inference_preserved(self):
        with patch("adaptive_metrics.data_root", side_effect=KeyError):
            self.assertEqual(adaptive_metrics.measure("Neural Core", lambda: "answer"), "answer")
            with self.assertRaises(RuntimeError):
                adaptive_metrics.measure("Neural Core", lambda: (_ for _ in ()).throw(RuntimeError("failure")))
