import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from private_knowledge_inference import answer_private
from knowledge_gateway import KnowledgeDenied


class Retrieval:
    embedder = None

    def __init__(self, memory):
        self.memory = memory

    def search(self, scope, question, **kwargs):
        return {"results": self.memory.recall(scope, question)}


class PrivateInferenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.memory = NeuralMemory(Path(self.tmp.name) / "memory.db")
        self.ident = self.memory.teach("T1:U1", "U1", "DNS", "local fact")
        self.memory.teach("T1:U2", "U2", "DNS", "other private fact")
        self.retrieval = Retrieval(self.memory)
        self.body = {"team_id": "T1", "user_id": "U1"}

    def answer(self, model="llama3.2:latest", question="DNS", **flags):
        return answer_private(self.memory, self.retrieval, question, self.body,
                              "T1", {"U1"}, model, **flags)

    @patch("private_knowledge_inference.LocalIntelligence")
    def test_disabled_and_wrong_model(self, ai):
        with self.assertRaises(KnowledgeDenied):
            self.answer()
        with self.assertRaises(KnowledgeDenied):
            self.answer("remote:cloud", enabled=True, local_verified=True)
        ai.assert_not_called()

    @patch("private_knowledge_inference.LocalIntelligence")
    @patch("private_knowledge_inference.requests.Session")
    def test_local_only_context(self, sessions, ai):
        ai.return_value.answer.return_value = "answer"
        result = self.answer(enabled=True, local_verified=True)
        self.assertIn(self.ident, result)
        session = sessions.return_value.__enter__.return_value
        self.assertFalse(session.trust_env)
        self.assertIs(ai.call_args.kwargs["session"], session)
        evidence = ai.return_value.answer.call_args.args[1]
        self.assertIn("local fact", evidence["private_evidence"])
        self.assertNotIn("other private fact", evidence["private_evidence"])

    @patch("private_knowledge_inference.LocalIntelligence")
    def test_no_matches_no_inference(self, ai):
        self.assertIn("No relevant", self.answer(question="unknown", enabled=True, local_verified=True))
        ai.assert_not_called()

    @patch("private_knowledge_inference.LocalIntelligence")
    def test_failure_does_not_fallback(self, ai):
        ai.return_value.answer.side_effect = RuntimeError("offline")
        with self.assertRaises(RuntimeError):
            self.answer(enabled=True, local_verified=True)
        self.assertEqual(ai.call_count, 1)

    @patch("private_knowledge_inference.LocalIntelligence")
    def test_long_answer_preserves_all_retrieved_ids(self, ai):
        second = self.memory.teach("T1:U1", "U1", "DNS", "second fact")
        ai.return_value.answer.return_value = "x" * 12000
        result = self.answer(enabled=True, local_verified=True)
        self.assertLessEqual(len(result), 3000)
        self.assertIn("[Answer truncated]", result)
        suffix = result.split("Retrieved source IDs: ")[-1]
        self.assertEqual(set(suffix.split(", ")), {self.ident, second})
