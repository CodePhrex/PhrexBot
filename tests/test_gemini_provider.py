import unittest
from unittest.mock import MagicMock
from gemini_provider import GeminiProvider

class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.quota = MagicMock()
        self.provider = GeminiProvider("test-key", "gemini-2.5-flash", self.quota, self.session)
        self.response = self.session.post.return_value.__enter__.return_value
        self.response.status_code = 200
        self.response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "hidden", "thought": True}, {"text": "answer"}]}}]}
        self.identity = dict(user_id="U1", team_id="T1", expected_team="T1", administrators={"U1"}, public_approved=True)

    def test_public(self):
        self.assertEqual(self.provider.answer("What is gravity?", **self.identity), "answer")
        self.quota.reserve.assert_called_once()
        self.assertFalse(self.session.post.call_args.kwargs["allow_redirects"])

    def test_private(self):
        with self.assertRaises(PermissionError):
            self.provider.answer("private repository status", **self.identity)
        self.session.post.assert_not_called()
        self.quota.reserve.assert_not_called()

    def test_quota(self):
        self.quota.reserve.side_effect = RuntimeError("quota exhausted")
        with self.assertRaises(RuntimeError):
            self.provider.answer("hello", **self.identity)
        self.session.post.assert_not_called()

    def test_suspension(self):
        self.response.status_code = 403
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                self.provider.answer("hello", **self.identity)
        self.session.post.assert_called_once()

    def test_malformed(self):
        self.response.json.return_value = {"candidates": []}
        with self.assertRaises(RuntimeError):
            self.provider.answer("hello", **self.identity)

    def test_model(self):
        with self.assertRaises(ValueError):
            GeminiProvider("key", "other", self.quota)
