import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from model_quota import ModelQuota
from groq_registry import DEFAULT_CHAT

class SnapshotTests(unittest.TestCase):
    def test_snapshot(self):
        with TemporaryDirectory() as root:
            path = Path(root)/"quota.db"
            now = [100000]
            quota = ModelQuota(path,clock=lambda:now[0])
            self.assertIsNone(quota.snapshot(DEFAULT_CHAT))
            self.assertFalse(path.exists())
            quota.reserve(DEFAULT_CHAT)
            self.assertEqual(quota.snapshot(DEFAULT_CHAT)["minute"]["remaining_tokens"],5888)
            now[0] += 60
            self.assertEqual(quota.snapshot(DEFAULT_CHAT)["minute"]["remaining_requests"],24)
            self.assertEqual(quota.snapshot(DEFAULT_CHAT)["day"]["remaining_requests"],799)
            now[0] -= 61
            with self.assertRaises(RuntimeError):
                quota.snapshot(DEFAULT_CHAT)
