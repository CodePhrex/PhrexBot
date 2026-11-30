import unittest
from unittest.mock import Mock
from voice_transcription import transcribe

class VoiceTests(unittest.TestCase):
    def test_default_denied(self):
        transport=Mock()
        with self.assertRaises(PermissionError):
            transcribe(b"audio",transport=transport)
        transport.assert_not_called()
    def test_quota_before_transport(self):
        transport=Mock(return_value="hello")
        reserve=Mock(side_effect=RuntimeError("quota"))
        args=dict(enabled=True,consent=True,authorized=True,transport=transport,reserve=reserve)
        with self.assertRaises(RuntimeError):
            transcribe(b"audio",**args)
        transport.assert_not_called()
        reserve.side_effect=None
        self.assertEqual(transcribe(b"audio",**args),"hello")
    def test_wrong_capability(self):
        with self.assertRaises(ValueError):
            transcribe(b"audio",enabled=True,consent=True,authorized=True,model="openai/gpt-oss-20b")
