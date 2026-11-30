import unittest
from unittest.mock import Mock, patch
from adaptive_routing import public_answer, configured_cloud, classify

class RoutingTests(unittest.TestCase):
    def test_cloud_first(self):
        cloud, local = Mock(), Mock()
        cloud.answer.return_value = "cloud answer"
        answer = public_answer(cloud, local, "hello")
        self.assertEqual(answer, cloud.answer.return_value)
        self.assertEqual(answer.tier, "Neural Cloud")
        cloud.answer.assert_called_once_with("hello", public_approved=True)
        local.answer.assert_not_called()
    def test_fallback(self):
        cloud, local = Mock(), Mock()
        cloud.answer.side_effect = RuntimeError()
        local.answer.return_value = "local answer"
        self.assertEqual(public_answer(cloud, local, "hello").tier, "Neural Core")
        local.answer.assert_called_once_with("hello", {})
    def test_denied(self):
        cloud, local = Mock(), Mock()
        cloud.answer.side_effect = PermissionError()
        with self.assertRaises(PermissionError): public_answer(cloud, local, "hello")
        local.answer.assert_not_called()
    @patch.dict("os.environ", {}, clear=True)
    def test_disabled(self):
        self.assertIsNone(configured_cloud())

    def test_classification(self):
        for q in ("Explain quantum computing", "-c What is gravity?", "hello"):
            self.assertTrue(classify(q)[1])
        for q in ("-l Explain quantum computing", "-c Explain my private project", "Explain gravity password=secret", "public: my token", "What is Droid Lab?"):
            self.assertFalse(classify(q)[1])
        self.assertEqual(classify("-l hello"), ("hello", False))

    @patch.dict("os.environ", {"PHREX_CLOUD_ENABLED": "true", "PHREX_CLOUD_PROVIDER": "groq", "PHREX_GROQ_API_KEY": "test-key", "PHREX_GROQ_FREE_TIER_CONFIRMED": "true", "PHREX_GROQ_DAILY_REQUESTS": "10", "PHREX_GROQ_DAILY_RESERVED_TOKENS": "5120"}, clear=True)
    def test_groq_config(self):
        from cloud_provider import GroqProvider
        from pathlib import Path
        with patch("runtime_paths.data_root", return_value=Path.cwd()):
            self.assertIsInstance(configured_cloud(), GroqProvider)

    @patch.dict("os.environ", {"PHREX_CLOUD_ENABLED": "true", "PHREX_CLOUD_PROVIDER": "groq"}, clear=True)
    def test_missing_key(self):
        self.assertIsNone(configured_cloud())

    @patch.dict("os.environ", {"PHREX_CLOUD_ENABLED": "true", "PHREX_CLOUD_PROVIDER": "unknown"}, clear=True)
    def test_unknown_provider(self):
        self.assertIsNone(configured_cloud())

class TierFeedbackTests(unittest.TestCase):
    def test_cloud_fallback_reports_actual_attempts(self):
        from unittest.mock import Mock, patch
        cloud = Mock()
        cloud.answer.side_effect = RuntimeError('unavailable')
        local = Mock()
        local.answer.return_value = "local answer"
        stages = []
        with patch.dict('os.environ', {'PHREX_NEURAL_LITE_ENABLED':'false'}):
            public_answer(cloud, local, 'hello', progress=stages.append)
        self.assertEqual(stages, ['Neural Cloud | Processing public request', 'Neural Core | Processing local request'])
