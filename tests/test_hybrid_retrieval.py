import tempfile
import unittest
from pathlib import Path
from neural_memory import NeuralMemory
from hybrid_retrieval import HybridRetrieval
from local_embeddings import EmbeddingUnavailable


class FakeEmbedder:
    model = "test-v1"
    def embed(self, text):
        return (1, 0) if any(word in text for word in ("vehicle", "automobile")) else (0, 1)


class HybridRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.memory = NeuralMemory(Path(self.tmp.name) / "memory.db")

    def test_semantic_matches_and_scope(self):
        ident = self.memory.teach("a", "u", "automobile", "engine maintenance")
        private = self.memory.teach("b", "v", "vehicle", "private fact")
        retrieval = HybridRetrieval(self.memory, FakeEmbedder())
        retrieval.vectors.index("a", ident, retrieval.embedder)
        retrieval.vectors.index("b", private, retrieval.embedder)
        result = retrieval.search("a", "vehicle")
        self.assertEqual(result["mode"], "hybrid")
        self.assertEqual([r["id"] for r in result["results"]], [ident])
        self.assertEqual(result["results"][0]["channels"], ["semantic"])
        self.memory.forget("a", ident)
        self.assertEqual(retrieval.search("a", "vehicle")["results"], [])

    def test_fallback_and_budget(self):
        class Offline(FakeEmbedder):
            def embed(self, text):
                raise EmbeddingUnavailable("offline")
        self.memory.teach("a", "u", "DNS", "network resolution")
        result = HybridRetrieval(self.memory, Offline()).search("a", "DNS", budget=5)
        self.assertEqual(result["mode"], "lexical_embedding_unavailable")
        self.assertEqual(result["results"][0]["content"], "netwo")
        self.assertEqual(result["results"][0]["channels"], ["lexical"])

    def test_lexical_only(self):
        self.memory.teach("a", "u", "DNS", "resolution")
        result = HybridRetrieval(self.memory).search("a", "DNS")
        self.assertEqual(result["mode"], "lexical")
        self.assertEqual(len(result["results"]), 1)
