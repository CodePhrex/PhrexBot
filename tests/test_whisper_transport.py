import io
import wave
import unittest
from unittest.mock import MagicMock, Mock
from whisper_transport import WhisperTransport

class WhisperTests(unittest.TestCase):
    def test_transport(self):
        buf=io.BytesIO()
        with wave.open(buf,"wb") as wav:
            wav.setparams((1,2,8000,0,"NONE","not compressed"))
            wav.writeframes(b"\x00\x00"*8000)
        session=MagicMock()
        response=session.post.return_value.__enter__.return_value
        response.status_code=200
        response.json.return_value={"text":"hello"}
        reserve=Mock()
        transport=WhisperTransport("key",enabled=True,free_tier_confirmed=True,reserve=reserve,session=session)
        model="whisper-large-v3-turbo"
        self.assertEqual(transport(model,buf.getvalue()),"hello")
        reserve.assert_called_once_with(model,10)
        reserve.side_effect=RuntimeError()
        with self.assertRaises(RuntimeError):
            transport(model,buf.getvalue())
        with self.assertRaises(RuntimeError):
            transport(model,b"invalid")
        session.post.assert_called_once()
    def test_disabled(self):
        session=Mock()
        with self.assertRaises(PermissionError):
            WhisperTransport("key",session=session)("whisper-large-v3",b"audio")
        session.post.assert_not_called()
