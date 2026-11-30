import unittest
from unittest.mock import MagicMock
from openrouter_provider import OpenRouterProvider

class OpenRouterTests(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.quota = MagicMock()
        self.provider = OpenRouterProvider("test-key", "openai/gpt-oss-20b:free", self.quota, self.session)
        self.response = self.session.post.return_value.__enter__.return_value
        self.response.status_code = 200
        self.response.json.return_value = {"choices": [{"message": {"content": "answer"}}]}
        self.identity = dict(user_id="U1", team_id="T1", expected_team="T1", administrators={"U1"}, public_approved=True)

    def test_public(self):
        self.assertEqual(self.provider.answer("What is gravity?", **self.identity), "answer")
        self.quota.reserve.assert_called_once()
        args = self.session.post.call_args.kwargs
        self.assertEqual(args["json"]["provider"]["max_price"], {"prompt": 0, "completion": 0})
        self.assertFalse(args["json"]["provider"]["allow_fallbacks"])
        self.assertFalse(args["allow_redirects"])

    def test_private(self):
        with self.assertRaises(PermissionError):
            self.provider.answer("private repository status", **self.identity)
        self.session.post.assert_not_called()

    def test_quota(self):
        self.quota.reserve.side_effect = RuntimeError("quota exhausted")
        with self.assertRaises(RuntimeError):
            self.provider.answer("hello", **self.identity)
        self.session.post.assert_not_called()

    def test_paid_model_rejected(self):
        with self.assertRaises(ValueError):
            OpenRouterProvider("key", "openai/gpt-oss-20b", self.quota)

    def test_payment_suspension(self):
        self.response.status_code = 402
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                self.provider.answer("hello", **self.identity)
        self.session.post.assert_called_once()

    def test_malformed(self):
        self.response.json.return_value = {"choices": []}
        with self.assertRaises(RuntimeError):
            self.provider.answer("hello", **self.identity)
