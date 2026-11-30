import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from cloud_quota import CloudQuota

class QuotaTests(unittest.TestCase):
    def test_persistent_limit(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "quota.db"
            CloudQuota(path, 1, 1024).reserve()
            with self.assertRaisesRegex(RuntimeError, "exhausted"):
                CloudQuota(path, 1, 1024).reserve()

    def test_token_reservation(self):
        with TemporaryDirectory() as d:
            q = CloudQuota(Path(d) / "quota.db", 10, 512)
            q.reserve()
            with self.assertRaisesRegex(RuntimeError, "exhausted"):
                q.reserve()

    def test_unavailable(self):
        with TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError, "unavailable"):
                CloudQuota(Path(d) / "missing" / "quota.db", 10, 512).reserve()
