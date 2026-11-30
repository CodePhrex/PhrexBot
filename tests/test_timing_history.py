import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from timing_history import TimingHistory, RETENTION

class TimingHistoryTests(unittest.TestCase):
    def test_numeric_only_and_retention(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "timing.db"
            payload = dict(total_duration=123, load_duration=True, eval_count=7, done_reason="PRIVATE", message="SECRET")
            TimingHistory(path, lambda: 1).record(payload, True)
            TimingHistory(path, lambda: RETENTION+2).record(payload, False)
            with closing(sqlite3.connect(path)) as db:
                rows = db.execute("SELECT tier,total_ns,load_ns,tokens,reason FROM timing").fetchall()
            self.assertEqual(rows, [("Neural Core",123,None,7,"unknown")])
    def test_invalid_total_not_stored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "timing.db"
            TimingHistory(path).record(dict(total_duration=True), True)
            self.assertFalse(path.exists())
