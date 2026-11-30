import unittest
from unittest.mock import Mock, MagicMock
from screening_transport import SafeguardTransport

class TransportTests(unittest.TestCase):
    def test_gate(self):
        session=Mock()
        transport=SafeguardTransport("key",session=session)
        self.assertFalse(transport("openai/gpt-oss-safeguard-20b","what is gravity"))
        session.post.assert_not_called()
    def test_verdict(self):
        session=MagicMock()
        response=session.post.return_value.__enter__.return_value
        response.status_code=200
        reserve=Mock()
        transport=SafeguardTransport("key",enabled=True,free_tier_confirmed=True,reserve=reserve,session=session)
        model="openai/gpt-oss-safeguard-20b"
        for value,expected in [('{"violation":0}',True),('{"violation":true}',False),('{"violation":1}',False),('invalid',False)]:
            response.json.return_value={"choices":[{"message":{"content":value}}]}
            self.assertEqual(transport(model,"what is gravity"),expected)
        reserve.side_effect=RuntimeError()
        self.assertFalse(transport(model,"what is gravity"))
        self.assertEqual(session.post.call_count,4)
