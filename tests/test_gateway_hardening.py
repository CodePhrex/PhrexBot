import unittest
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import closing
from cloud_quota import CloudQuota
from cloud_provider import GroqProvider, ProviderCircuit
from datetime import datetime, timezone

class GatewayHardeningTests(unittest.TestCase):
    def test_corrupt_quota(self):
        with TemporaryDirectory() as root:
            path = Path(root)/"quota.db"
            quota = CloudQuota(path, 10, 5120)
            quota.reserve()
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE quota SET requests=-1")
            with self.assertRaisesRegex(RuntimeError, "unavailable"):
                quota.reserve()
    def test_transport(self):
        with closing(GroqProvider("test").session) as session:
            self.assertFalse(session.trust_env)
    def test_large_retry_after(self):
        circuit = ProviderCircuit(clock=lambda: 0)
        circuit.failure(429, "9"*400)
        self.assertEqual(circuit.until,86400)
