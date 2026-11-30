import unittest
from unittest.mock import MagicMock
from cloud_provider import GroqProvider

class GroqTests(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.response = self.session.post.return_value.__enter__.return_value
        self.response.status_code = 200
        self.response.json.return_value = {"choices": [{"message": {"content": "answer"}}]}
        self.provider = GroqProvider("test-key", self.session)
        self.identity = dict(user_id="U1", team_id="T1", expected_team="T1", administrators={"U1"}, public_approved=True)

    def test_public(self):
        self.assertEqual(self.provider.answer("What is gravity?", **self.identity), "answer")
        kwargs = self.session.post.call_args.kwargs
        self.assertEqual(kwargs["json"]["messages"], [{"role": "system", "content": __import__("cloud_provider").PUBLIC_SYSTEM}, {"role": "user", "content": "what is gravity"}])
        self.assertFalse(kwargs["allow_redirects"])

    def test_private(self):
        with self.assertRaises(PermissionError):
            self.provider.answer("private repository status", **self.identity)
        self.session.post.assert_not_called()

    def test_wrong_team(self):
        self.identity["team_id"] = "T2"
        with self.assertRaises(PermissionError):
            self.provider.answer("hello", **self.identity)
        self.session.post.assert_not_called()

    def test_http_failure(self):
        self.response.status_code = 429
        with self.assertRaisesRegex(RuntimeError, "429"):
            self.provider.answer("hello", **self.identity)

    def test_malformed(self):
        self.response.json.return_value = {"choices": []}
        with self.assertRaises(RuntimeError):
            self.provider.answer("hello", **self.identity)

    def test_payment_suspends(self):
        self.response.status_code = 402
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                self.provider.answer("hello", **self.identity)
        self.session.post.assert_called_once()

    def test_rate_limit_cooldown(self):
        self.response.status_code = 429
        self.response.headers = {"Retry-After": "120"}
        self.provider.circuit.clock = lambda: 100
        with self.assertRaises(RuntimeError):
            self.provider.answer("hello", **self.identity)
        self.assertEqual(self.provider.circuit.until, 220)
        with self.assertRaises(RuntimeError):
            self.provider.answer("hello", **self.identity)
        self.session.post.assert_called_once()
        self.provider.circuit.clock = lambda: 221
        self.response.status_code = 200
        self.assertEqual(self.provider.answer("hello", **self.identity), "answer")

    def test_busy(self):
        self.provider.circuit.acquire()
        try:
            with self.assertRaises(RuntimeError):
                self.provider.answer("hello", **self.identity)
            self.session.post.assert_not_called()
        finally:
            self.provider.circuit.lock.release()
