import tempfile
import unittest
from pathlib import Path

from neural_memory import NeuralMemory
from knowledge_retrieval import KnowledgeRetrieval


class KnowledgeRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.memory = NeuralMemory(Path(self.tmp.name) / "memory.db")

    def test_backfill_ranking_and_isolation(self):
        preferred = self.memory.teach("a", "u", "DNS", "Networking basics")
        self.memory.teach("a", "u", "Networking", "DNS basics")
        self.memory.teach("b", "v", "DNS", "Private information")
        retrieval = KnowledgeRetrieval(self.memory)
        rows = retrieval.search("a", "DNS")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["id"], preferred)
        self.assertNotIn("Private information", str(rows))
        self.assertEqual(retrieval.search("c", "DNS"), [])

    def test_mutations_and_budget(self):
        retrieval = KnowledgeRetrieval(self.memory)
        ident = self.memory.teach("a", "u", "Network", "Original fact")
        self.assertEqual(retrieval.search("a", "original")[0]["id"], ident)
        self.memory.correct("a", "u", ident, "Revised information")
        self.assertEqual(retrieval.search("a", "original"), [])
        self.assertEqual(retrieval.search("a", "revised", budget=4)[0]["content"], "Revi")
        self.assertEqual(KnowledgeRetrieval(self.memory).search("a", "revised")[0]["id"], ident)
        self.memory.forget("a", ident)
        self.assertEqual(retrieval.search("a", "revised"), [])

    def test_query_validation(self):
        retrieval = KnowledgeRetrieval(self.memory)
        self.assertEqual(retrieval.search("a", '"*()'), [])
        with self.assertRaises(ValueError):
            retrieval.search("a", "DNS", limit=21)
        with self.assertRaises(ValueError):
            retrieval.search("a", "DNS", budget=0)

    def test_document_index_removal(self):
        from document_ingestion import DocumentIngestion
        inbox = self.memory.path.parent / "inbox"
        inbox.mkdir()
        (inbox / "network.md").write_text("DNS unique document fact", encoding="utf-8")
        retrieval = KnowledgeRetrieval(self.memory)
        documents = DocumentIngestion(self.memory, inbox)
        result = documents.ingest("a", "u", "network.md")
        self.assertEqual(len(retrieval.search("a", "unique")), 1)
        self.assertTrue(documents.remove("a", result["document_id"]))
        self.assertEqual(retrieval.search("a", "unique"), [])

    def test_search_command(self):
        from unittest.mock import patch
        from memory_commands import memory_command
        import os
        self.memory.teach("T1:U1", "U1", "DNS", "Public example fact")
        self.memory.teach("T1:U2", "U2", "DNS", "Other scope fact")
        body = {"team_id": "T1", "user_id": "U1"}
        with patch.dict(os.environ, {"PHREX_MEMORY_DB": str(self.memory.path), "PHREX_MEMORY_SEARCH_ENABLED": "0"}):
            self.assertIn("disabled", memory_command("search DNS", body, "T1", {"U1"}))
            os.environ["PHREX_MEMORY_SEARCH_ENABLED"] = "1"
            self.assertIn("Administrator", memory_command("search DNS", body, "T1", {"U2"}))
            result = memory_command("search DNS", body, "T1", {"U1"})
            self.assertIn("Public example fact", result)
            self.assertNotIn("Other scope fact", result)
