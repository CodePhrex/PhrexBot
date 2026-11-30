import unittest
from unittest.mock import Mock
from groq_selection import select_model
from cloud_provider import GroqProvider

class SelectionTests(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(select_model("explain calculus"),"openai/gpt-oss-20b")
        self.assertEqual(select_model("explain calculus",True),"openai/gpt-oss-120b")
        self.assertEqual(select_model("what is gravity",True),"openai/gpt-oss-20b")
    def test_quota_blocks_transport(self):
        session=Mock()
        quota=Mock()
        quota.reserve.side_effect=RuntimeError("Model quota exhausted")
        provider=GroqProvider("test",session=session,model_quota=quota,advanced=True)
        with self.assertRaises(RuntimeError):
            provider.answer("explain calculus",user_id="U",team_id="T",expected_team="T",administrators={"U"},public_approved=True)
        quota.reserve.assert_called_once_with("openai/gpt-oss-120b")
        session.post.assert_not_called()

    def test_exhaustion_tries_one_alternative(self):
        from model_quota import ModelQuotaExhausted
        session=Mock()
        quota=Mock()
        quota.reserve.side_effect=[ModelQuotaExhausted("exhausted"),RuntimeError("storage unavailable")]
        provider=GroqProvider("test",session=session,model_quota=quota,advanced=True)
        with self.assertRaises(RuntimeError):
            provider.answer("explain calculus",user_id="U",team_id="T",expected_team="T",administrators={"U"},public_approved=True)
        self.assertEqual([c.args[0] for c in quota.reserve.call_args_list],["openai/gpt-oss-120b","openai/gpt-oss-20b"])
        session.post.assert_not_called()
