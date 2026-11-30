import tempfile
import unittest
from pathlib import Path
from model_quota import ModelQuota

class ModelQuotaTests(unittest.TestCase):
    def test_persistence_isolation_and_window(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/"quota.db"
            now=[100000]
            q=ModelQuota(path,lambda:now[0])
            for _ in range(12): q.reserve("openai/gpt-oss-20b")
            with self.assertRaises(RuntimeError): ModelQuota(path,lambda:now[0]).reserve("openai/gpt-oss-20b")
            q.reserve("openai/gpt-oss-120b")
            now[0]+=60
            q.reserve("openai/gpt-oss-20b")
            now[0]-=1
            with self.assertRaises(RuntimeError): q.reserve("openai/gpt-oss-20b")
    def test_invalid_and_unavailable(self):
        with tempfile.TemporaryDirectory() as root:
            q=ModelQuota(Path(root)/"missing"/"quota.db")
            with self.assertRaises(ValueError): q.reserve("whisper-large-v3")
            with self.assertRaises(ValueError): q.reserve("openai/gpt-oss-20b",True)
            with self.assertRaises(RuntimeError): q.reserve("openai/gpt-oss-20b")
    def test_daily_limit(self):
        with tempfile.TemporaryDirectory() as root:
            now=[100000]
            q=ModelQuota(Path(root)/"quota.db",lambda:now[0])
            for _ in range(25):
                q.reserve("openai/gpt-oss-20b",6400)
                now[0]+=60
            with self.assertRaises(RuntimeError): q.reserve("openai/gpt-oss-20b",1)
