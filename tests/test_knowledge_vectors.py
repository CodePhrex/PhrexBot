import tempfile
import unittest
from pathlib import Path
from neural_memory import NeuralMemory
from knowledge_vectors import KnowledgeVectors


class FakeEmbedder:
    model = "test-v1"

    def embed(self, text):
        return (1, 0) if "vehicle" in text else (0, 1)


class KnowledgeVectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.memory = NeuralMemory(Path(self.tmp.name) / "memory.db")
        self.vectors = KnowledgeVectors(self.memory)
        self.embedder = FakeEmbedder()

    def test_ranking_and_isolation(self):
        first = self.memory.teach("a", "u", "vehicle", "maintenance")
        second = self.memory.teach("a", "u", "network", "DNS")
        private = self.memory.teach("b", "v", "vehicle", "private")
        for scope, ident in (("a", first), ("a", second), ("b", private)):
            self.assertTrue(self.vectors.index(scope, ident, self.embedder))
        self.assertFalse(self.vectors.index("a", private, self.embedder))
        results = self.vectors.search("a", "test-v1", (1, 0))
        self.assertEqual([r["id"] for r in results], [first, second])
        self.assertEqual(results[0]["similarity"], 1.0)
        self.assertEqual(self.vectors.search("a", "different-model", (1, 0)), [])
        self.assertEqual(self.vectors.search("a", "test-v1", (1, 0, 0)), [])

    def test_mutation_invalidation(self):
        ident = self.memory.teach("a", "u", "vehicle", "maintenance")
        self.assertTrue(self.vectors.index("a", ident, self.embedder))
        self.memory.correct("a", "u", ident, "new information")
        self.assertEqual(self.vectors.search("a", "test-v1", (1, 0)), [])
        self.assertTrue(self.vectors.index("a", ident, self.embedder))
        self.memory.forget("a", ident)
        self.assertEqual(self.vectors.search("a", "test-v1", (1, 0)), [])

    def test_racing_update(self):
        ident = self.memory.teach("a", "u", "vehicle", "maintenance")
        memory = self.memory
        class UpdatingEmbedder(FakeEmbedder):
            def embed(self, text):
                memory.correct("a", "u", ident, "changed during embedding")
                return (1, 0)
        self.assertFalse(self.vectors.index("a", ident, UpdatingEmbedder()))
        self.assertEqual(self.vectors.search("a", "test-v1", (1, 0)), [])

    def test_document_removal(self):
        from document_ingestion import DocumentIngestion
        inbox = self.memory.path.parent / "inbox"
        inbox.mkdir()
        (inbox / "vehicle.txt").write_text("vehicle maintenance", encoding="utf-8")
        ingestion = DocumentIngestion(self.memory, inbox)
        doc = ingestion.ingest("a", "u", "vehicle.txt")
        ident = self.memory.recall("a", "vehicle")[0]["id"]
        self.assertTrue(self.vectors.index("a", ident, self.embedder))
        self.assertTrue(ingestion.remove("a", doc["document_id"]))
        self.assertEqual(self.vectors.search("a", "test-v1", (1, 0)), [])
