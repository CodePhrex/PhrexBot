from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from contextlib import closing
import tempfile
import unittest
from runtime_health import inventory_health, inventory_path

class HealthTests(unittest.TestCase):
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.db"
            self.assertEqual(inventory_health(path)["state"], "unknown")
            self.assertFalse(path.exists())
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE repository_inventory(last_seen TEXT)")
                db.execute("INSERT INTO repository_inventory VALUES (?)", ("2026-01-01T00:00:00+00:00",))
            self.assertEqual(inventory_health(path, datetime(2026,1,1,0,15,tzinfo=timezone.utc))["state"], "fresh")
            self.assertEqual(inventory_health(path, datetime(2026,1,1,1,tzinfo=timezone.utc))["state"], "stale")

    def test_service_inventory_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            self.assertEqual(inventory_path({"PHREX_DATA_ROOT": str(root)}), root / "projects.db")
            self.assertEqual(inventory_path({"PHREX_DATA_ROOT": str(root), "PHREX_PROJECT_DB": str(root / "custom.db")}), root / "custom.db")

    def test_native_and_legacy_process_detection(self):
        from types import SimpleNamespace
        from runtime_health import process_health
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            def proc(pid, script, cwd):
                return SimpleNamespace(info={"pid": pid, "cmdline": ["python.exe", script], "cwd": str(cwd)})
            native = proc(1, str(root / "service_entry.py"), root)
            legacy = proc(2, "bot.py", root)
            unrelated = proc(3, "service_entry.py", root / "other")
            self.assertEqual(process_health(root, [native]), {"state": "observed", "process_count": 1})
            self.assertEqual(process_health(root, [native, legacy, unrelated])["process_count"], 2)
            self.assertEqual(process_health(root, [unrelated])["state"], "not_observed")
