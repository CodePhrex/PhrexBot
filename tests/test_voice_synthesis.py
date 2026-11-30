import unittest
from unittest.mock import Mock
from voice_synthesis import synthesize

class SynthesisTests(unittest.TestCase):
    def test_default_denied(self):
        transport=Mock()
        with self.assertRaises(PermissionError):
            synthesize("You are welcome.",transport=transport)
        transport.assert_not_called()
    def test_private_and_quota(self):
        transport=Mock(return_value=b"audio")
        reserve=Mock(side_effect=RuntimeError("quota"))
        args=dict(enabled=True,consent=True,authorized=True,transport=transport,reserve=reserve)
        with self.assertRaises(PermissionError):
            synthesize("Private project status",**args)
        reserve.assert_not_called()
        with self.assertRaises(RuntimeError):
            synthesize("You are welcome.",**args)
        transport.assert_not_called()
        reserve.side_effect=None
        self.assertEqual(synthesize("You are welcome.",**args),b"audio")
    def test_wrong_capability(self):
        with self.assertRaises(ValueError):
            synthesize("You are welcome.",enabled=True,consent=True,authorized=True,model="whisper-large-v3")
