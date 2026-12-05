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
