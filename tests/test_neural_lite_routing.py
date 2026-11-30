import unittest
from unittest.mock import patch, Mock
from adaptive_routing import public_answer
from intelligence import LocalIntelligence

class LiteRoutingTests(unittest.TestCase):
    def setUp(self):
        self.local = LocalIntelligence('primary')
        self.local.answer = Mock(return_value='core')
        self.identity = dict(user_id='U',team_id='T',expected_team='T',administrators={'U'})

    @patch('adaptive_routing.measure', side_effect=lambda label, call: call())
    @patch.dict('os.environ', {'PHREX_NEURAL_LITE_ENABLED':'true'})
    def test_public_only(self, measure):
        with patch.object(LocalIntelligence,'answer',return_value='lite') as answer:
            self.assertEqual(public_answer(None,self.local,'hello',**self.identity),'lite')
            answer.assert_called_once_with('hello',{},**self.identity)
            self.assertEqual(measure.call_args.args[0],'Neural Lite')
            self.assertEqual(public_answer(None,self.local,'private details',**self.identity),'core')
            self.assertEqual(public_answer(None,self.local,'-l hello',**self.identity),'core')

    @patch('adaptive_routing.measure', side_effect=lambda label, call: call())
    @patch.dict('os.environ', {'PHREX_NEURAL_LITE_ENABLED':'false'})
    def test_disabled(self, measure):
        self.assertEqual(public_answer(None,self.local,'hello',**self.identity),'core')
