import unittest
from unittest.mock import Mock, patch
from adaptive_routing import public_answer, configured_cloud, classify

class RoutingTests(unittest.TestCase):
    def test_cloud_first(self):
        cloud, local = Mock(), Mock()
        self.assertEqual(public_answer(cloud, local, "hello"), cloud.answer.return_value)
        cloud.answer.assert_called_once_with("hello", public_approved=True)
        local.answer.assert_not_called()
    def test_fallback(self):
        cloud, local = Mock(), Mock()
        cloud.answer.side_effect = RuntimeError()
        public_answer(cloud, local, "hello")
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
