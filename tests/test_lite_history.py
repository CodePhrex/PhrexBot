import tempfile
import unittest
from pathlib import Path
from historical_metrics import History

class LiteHistoryTests(unittest.TestCase):
    def test_separate_persistent_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'history.db'
            history = History(path)
            history.record('Neural Lite',True,838)
            history.record('Neural Lite',False,1000)
            history.record('Neural Core',True,20221)
            rows = History(path).summary()
            self.assertEqual(rows['Neural Lite']['attempts'],2)
            self.assertEqual(rows['Neural Lite']['successes'],1)
            self.assertEqual(rows['Neural Lite']['median_ms'],919)
            self.assertEqual(rows['Neural Lite']['p95_ms'],1000)
            self.assertEqual(rows['Neural Core']['attempts'],1)
