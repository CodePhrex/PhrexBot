import unittest
from unittest.mock import patch, Mock
from adaptive_routing import local_public_answer
from intelligence import LocalIntelligence
from inference_admission import ResourceBusy

class LocalFallbackTests(unittest.TestCase):
    def setUp(self):
        self.local = LocalIntelligence("primary")
        self.local.answer = Mock(side_effect=RuntimeError("Local inference unavailable"))
        self.identity = dict(user_id="U", team_id="T", expected_team="T", administrators={"U"})

    @patch.dict("os.environ", {"PHREX_LOCAL_FALLBACK_ENABLED":"true"})
    def test_fallback(self):
        with patch.object(LocalIntelligence, "answer", return_value="hello") as answer:
            self.assertEqual(local_public_answer(self.local, "hello", **self.identity), "hello")
            answer.assert_called_once_with("hello", {}, **self.identity)

    @patch.dict("os.environ", {"PHREX_LOCAL_FALLBACK_ENABLED":"false"})
    def test_disabled(self):
        with self.assertRaises(RuntimeError):
            local_public_answer(self.local, "hello", **self.identity)

    @patch.dict("os.environ", {"PHREX_LOCAL_FALLBACK_ENABLED":"true"})
    def test_pressure(self):
        self.local.answer.side_effect = ResourceBusy("busy")
        with self.assertRaises(ResourceBusy):
            local_public_answer(self.local, "hello", **self.identity)

    @patch.dict("os.environ", {"PHREX_LOCAL_FALLBACK_ENABLED":"true"})
    def test_private(self):
        with self.assertRaises(RuntimeError):
            local_public_answer(self.local, "private project details", **self.identity)
