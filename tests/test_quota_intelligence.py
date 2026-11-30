import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from cloud_quota import CloudQuota
from token_usage import record

class QuotaIntelligenceTests(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            q = CloudQuota(Path(root)/"quota.db", 2, 1024)
            self.assertEqual(q.snapshot()["remaining_requests"], 2)
            q.reserve()
            self.assertEqual(q.snapshot()["remaining_reserved_tokens"], 512)
            self.assertEqual(q.snapshot()["requests"], 1)

    def test_usage(self):
        with tempfile.TemporaryDirectory() as root, patch("token_usage.data_root", return_value=Path(root)):
            record("Groq", {"usage":{"total_tokens":105}})
            record("Groq", {"usage":{"total_tokens":20}})
            record("Groq", {"usage":{"total_tokens":True}})
            record("Gemini", {"usageMetadata":{"totalTokenCount":90}})
            with closing(sqlite3.connect(Path(root)/"token-usage.db")) as db:
                self.assertEqual(db.execute("SELECT provider,samples,tokens FROM usage ORDER BY provider").fetchall(), [("Gemini",1,90),("Groq",2,125)])
