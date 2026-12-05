import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from memory_commands import memory_command


class MemoryCommandsTests(unittest.TestCase):
    def test_lifecycle_and_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "memory.db"
            with patch.dict(os.environ, {"PHREX_MEMORY_DB": str(path)}):
                def cmd(question, user="U1", team="T1"):
                    return memory_command(question, {"user_id": user, "team_id": team},
                                          "T1", {"U1", "U2"})
                self.assertIn("Administrator", cmd("teach DNS | fact", "U3"))
                self.assertIn("Administrator", cmd("teach DNS | fact", team="T2"))
                self.assertFalse(path.exists())
                ident = cmd("teach DNS | Original fact").split()[-1]
                self.assertIn("Original fact", cmd("recall DNS"))
                self.assertIn("no matching", cmd("recall DNS", "U2"))
                self.assertIn("unavailable", cmd(f"correct {ident} | Wrong", "U2"))
                self.assertIn("unavailable", cmd(f"forget {ident} confirm", "U2"))
                self.assertIn("corrected", cmd(f"correct {ident} | Revised fact"))
                self.assertIn("Revised fact", cmd("recall DNS"))
                self.assertIn("Usage", cmd(f"forget {ident}"))
                self.assertIn("1 personal", cmd("memory status"))
                self.assertIn("removed", cmd(f"forget {ident} confirm"))
                self.assertIn("0 personal", cmd("knowledge"))

    def test_disabled(self):
        with patch.dict(os.environ, {"PHREX_MEMORY_DB": ""}):
            self.assertIn("disabled", memory_command("knowledge", {"user_id": "U1", "team_id": "T1"}, "T1", {"U1"}))

    def test_document_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inbox = root / "inbox"
            for user in ("U1", "U2"):
                (inbox / "T1" / user).mkdir(parents=True)
            (inbox / "T1" / "U1" / "network.md").write_text("DNS resolves names", encoding="utf-8")
            with patch.dict(os.environ, {
                "PHREX_MEMORY_DB": str(root / "memory.db"),
                "PHREX_MEMORY_INBOX": str(inbox),
                "PHREX_DOCUMENT_INGESTION_ENABLED": "0",
            }):
                def cmd(question, user="U1", team="T1"):
                    return memory_command(question, {"user_id": user, "team_id": team}, "T1", {"U1", "U2"})
                self.assertIn("disabled", cmd("ingest network.md"))
                os.environ["PHREX_DOCUMENT_INGESTION_ENABLED"] = "1"
                self.assertIn("Administrator", cmd("ingest network.md", "U3"))
                self.assertIn("Administrator", cmd("ingest network.md", team="T2"))
                self.assertIn("unavailable", cmd("ingest network.md", "U2"))
                self.assertIn("invalid", cmd("ingest ../network.md"))
                result = cmd("ingest network.md")
                self.assertIn("ingested", result)
                ident = result.split("ID ")[1].split(";")[0]
                self.assertIn("duplicate", cmd("ingest network.md"))
                self.assertIn(ident, cmd("documents"))
                self.assertIn("No imported", cmd("documents", "U2"))
                self.assertIn("DNS resolves names", cmd("recall DNS"))
                self.assertIn("unavailable", cmd(f"documents remove {ident} confirm", "U2"))
                self.assertIn("Usage", cmd(f"documents remove {ident}"))
                self.assertIn("removed", cmd(f"documents remove {ident} confirm"))
                self.assertIn("no matching", cmd("recall DNS"))
                self.assertTrue((inbox / "T1" / "U1" / "network.md").exists())

    def test_learning_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "memory.db"
            with patch.dict(os.environ, {"PHREX_MEMORY_DB": str(path), "PHREX_LEARNING_OBJECTIVES_ENABLED": "0"}):
                def cmd(q, user="U1", team="T1"):
                    return memory_command(q, {"user_id":user,"team_id":team}, "T1", {"U1","U2"})
                self.assertIn("disabled", cmd("learn DNS"))
                self.assertFalse(path.exists())
                os.environ["PHREX_LEARNING_OBJECTIVES_ENABLED"]="1"
                self.assertIn("Administrator", cmd("learn DNS","U3"))
                self.assertIn("Administrator", cmd("learn DNS",team="T2"))
                self.assertFalse(path.exists())
                ident=cmd("learn DNS").split()[-1]
                self.assertIn("already queued",cmd("learn dns"))
                self.assertIn("1 queued",cmd("learn status"))
                self.assertIn(ident,cmd("learn history"))
                self.assertIn("No learning",cmd("learn history","U2"))
                self.assertIn("unavailable",cmd("learn cancel "+ident,"U2"))
                self.assertIn("Usage",cmd("learn pause"))
                self.assertIn("Usage",cmd("learn cancel invalid"))
                self.assertIn("cancelled",cmd("learn cancel "+ident))
                self.assertIn("0 queued",cmd("learn status"))
                self.assertIn("0 personal",cmd("memory status"))
