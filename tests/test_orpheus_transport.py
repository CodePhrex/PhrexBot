import io
import wave
import unittest
from unittest.mock import MagicMock,Mock
from orpheus_transport import OrpheusTransport

class OrpheusTests(unittest.TestCase):
    def test_transport(self):
        buf=io.BytesIO()
        with wave.open(buf,"wb") as wav:
            wav.setparams((1,2,8000,0,"NONE","not compressed"))
            wav.writeframes(bytes(160))
        session=MagicMock()
        response=session.post.return_value.__enter__.return_value
        response.status_code=200
        response.iter_content.return_value=[buf.getvalue()]
        reserve=Mock()
        transport=OrpheusTransport("key",enabled=True,free_tier_confirmed=True,reserve=reserve,session=session)
        model="canopylabs/orpheus-v1-english"
        self.assertEqual(transport(model,"You are welcome."),buf.getvalue())
        reserve.assert_called_once_with(model,"You are welcome.")
        with self.assertRaises(PermissionError):
            transport(model,"private information")
        reserve.side_effect=RuntimeError()
        with self.assertRaises(RuntimeError):
            transport(model,"You are welcome.")
        session.post.assert_called_once()
    def test_disabled(self):
        session=Mock()
        with self.assertRaises(PermissionError):
            OrpheusTransport("key",session=session)("canopylabs/orpheus-v1-english","You are welcome.")
        session.post.assert_not_called()
