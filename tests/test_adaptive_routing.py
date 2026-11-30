import unittest
from unittest.mock import Mock, patch
from adaptive_routing import public_answer, configured_cloud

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
