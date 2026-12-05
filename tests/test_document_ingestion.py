import tempfile
import unittest
from pathlib import Path

from document_ingestion import DocumentIngestion, MAX_BYTES
from neural_memory import NeuralMemory


class DocumentIngestionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.inbox = root / "inbox"
        self.inbox.mkdir()
        self.memory = NeuralMemory(root / "memory.db")
        self.ingestion = DocumentIngestion(self.memory, self.inbox)

    def test_ingestion_and_deduplication(self):
        (self.inbox / "network.md").write_text("DNS resolves names", encoding="utf-8")
        result = self.ingestion.ingest("T:U1", "U1", "network.md")
        self.assertEqual(result["status"], "ingested")
        self.assertEqual(self.memory.recall("T:U1", "DNS")[0]["content"], "DNS resolves names")
        self.assertEqual(self.ingestion.ingest("T:U1", "U1", "network.md")["status"], "duplicate")
        self.assertEqual(self.memory.count("T:U1"), 1)
        self.assertEqual(self.memory.count("T:U2"), 0)
        self.assertEqual(self.ingestion.ingest("T:U2", "U2", "network.md")["status"], "ingested")

    def test_reject_invalid_documents(self):
        for filename in ("../secret.txt", "C:secret.txt", "file.exe"):
            with self.assertRaises(ValueError):
                self.ingestion.ingest("T:U1", "U1", filename)
        (self.inbox / "large.txt").write_bytes(b"x" * (MAX_BYTES + 1))
        (self.inbox / "binary.txt").write_bytes(b"abc\x00")
        for filename in ("large.txt", "binary.txt"):
            with self.assertRaises(ValueError):
                self.ingestion.ingest("T:U1", "U1", filename)
        self.assertEqual(self.memory.count("T:U1"), 0)

    def test_chunking(self):
        (self.inbox / "long.txt").write_text("x" * 17000, encoding="utf-8")
        result = self.ingestion.ingest("T:U1", "U1", "long.txt")
        self.assertEqual(result["chunks"], 2)
        self.assertEqual(self.memory.count("T:U1"), 2)

    def test_document_lifecycle(self):
        (self.inbox / "network.md").write_text("DNS " + "x" * 17000, encoding="utf-8")
        first = self.ingestion.ingest("T:U1", "U1", "network.md")
        second = self.ingestion.ingest("T:U2", "U2", "network.md")
        ident = first["document_id"]
        self.assertEqual(self.ingestion.inventory("T:U1")[0]["document_id"], ident)
        self.assertFalse(self.ingestion.remove("T:U2", ident))
        self.assertTrue(self.ingestion.remove("T:U1", ident))
        self.assertEqual(self.memory.count("T:U1"), 0)
        self.assertEqual(self.memory.count("T:U2"), 2)
        self.assertEqual(self.ingestion.inventory("T:U1"), [])
        self.assertEqual(self.ingestion.inventory("T:U2")[0]["document_id"], second["document_id"])
        self.assertEqual(self.ingestion.ingest("T:U1", "U1", "network.md")["status"], "ingested")
        self.assertTrue((self.inbox / "network.md").exists())

    def test_corrected_document_removal(self):
        (self.inbox / "network.md").write_text("DNS original fact", encoding="utf-8")
        document = self.ingestion.ingest("T:U1", "U1", "network.md")
        row = self.memory.recall("T:U1", "DNS")[0]
        self.assertTrue(self.memory.correct("T:U1", "U1", row["id"], "DNS corrected fact"))
        corrected = self.memory.recall("T:U1", "DNS")[0]
        self.assertEqual(corrected["source"], row["source"])
        self.assertEqual(corrected["content"], "DNS corrected fact")
        self.assertTrue(self.ingestion.remove("T:U1", document["document_id"]))
        self.assertEqual(self.memory.recall("T:U1", "DNS"), [])
        self.assertEqual(self.memory.count("T:U1"), 0)
