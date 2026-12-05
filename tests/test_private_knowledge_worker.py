import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from private_knowledge_worker import submit_explanation


class PrivateWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.body = {"team_id": "T1", "user_id": "U1"}
        self.env = {
            "PHREX_PRIVATE_INFERENCE_ENABLED": "1",
            "PHREX_PRIVATE_LOCAL_VERIFIED": "1",
            "PHREX_PRIVATE_MODEL": "llama3.2:latest",
            "PHREX_MEMORY_DB": str(Path(self.tmp.name) / "memory.db"),
        }

    def test_disabled_and_unauthorized_never_queue(self):
        with patch.dict(os.environ, self.env), patch("private_knowledge_worker._pool") as pool:
            respond = Mock()
            submit_explanation("DNS", self.body, "T1", {"U2"}, respond)
            self.assertIn("unauthorized", respond.call_args.kwargs["text"])
            os.environ["PHREX_PRIVATE_INFERENCE_ENABLED"] = "0"
            submit_explanation("DNS", self.body, "T1", {"U1"}, respond)
            self.assertIn("unavailable", respond.call_args.kwargs["text"])
            pool.submit.assert_not_called()

    def test_bounded_worker_and_failure_delivery(self):
        with patch.dict(os.environ, self.env), patch("private_knowledge_worker._pool") as pool:
            pool.submit.side_effect = lambda work: work()
            respond = Mock()
            with patch("hybrid_retrieval.HybridRetrieval"), patch(
                    "private_knowledge_inference.answer_private",
                    side_effect=RuntimeError("sensitive detail")):
                submit_explanation("DNS", self.body, "T1", {"U1"}, respond)
                result = respond.call_args.kwargs
                self.assertEqual(result["response_type"], "ephemeral")
                self.assertFalse(result["mrkdwn"])
                self.assertNotIn("sensitive detail", result["text"])
                self.assertIn("No cloud fallback", result["text"])
            with patch("hybrid_retrieval.HybridRetrieval"), patch(
                    "private_knowledge_inference.answer_private", return_value="private answer"):
                submit_explanation("DNS", self.body, "T1", {"U1"}, respond)
                self.assertEqual(respond.call_args.kwargs["text"], "private answer")

    def test_queue_submission_failure_releases_slot(self):
        with patch.dict(os.environ, self.env), patch("private_knowledge_worker._pool") as pool:
            respond = Mock()
            pool.submit.side_effect = RuntimeError("shutdown")
            submit_explanation("DNS", self.body, "T1", {"U1"}, respond)
            submit_explanation("DNS", self.body, "T1", {"U1"}, respond)
            self.assertEqual(pool.submit.call_count, 2)
            self.assertIn("execution unavailable", respond.call_args.kwargs["text"])
