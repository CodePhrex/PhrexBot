import tempfile
import unittest
from pathlib import Path
from neural_memory import NeuralMemory


class NeuralMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "memory.db"
        self.memory = NeuralMemory(self.path)

    def test_persistence_and_provenance(self):
        ident = self.memory.teach("team:user", "user", "Networking", "DNS resolves names")
        rows = NeuralMemory(self.path).recall("team:user", "DNS")
        self.assertEqual(rows[0]["id"], ident)
        self.assertEqual(rows[0]["actor"], "user")
        self.assertEqual(rows[0]["source"], "manual")
        self.assertTrue(rows[0]["created_at"].endswith("+00:00"))

    def test_scope_isolation(self):
        self.memory.teach("a", "user", "Private", "secret")
        self.assertEqual(self.memory.recall("b", "secret"), [])
        self.assertEqual(self.memory.count("b"), 0)

    def test_literal_search(self):
        self.memory.teach("a", "user", "Topic", "100%")
        self.memory.teach("a", "user", "Other", "unrelated")
        self.assertEqual(len(self.memory.recall("a", "%")), 1)
        self.assertEqual(self.memory.recall("a", "' OR 1=1 --"), [])

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.memory.teach("a", "user", "Topic", " ")
        with self.assertRaises(ValueError):
            self.memory.recall("a", "Topic", 51)
        self.assertEqual(self.memory.count("a"), 0)
