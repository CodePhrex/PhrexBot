import unittest
from unittest.mock import Mock, patch
from contextlib import nullcontext
from intelligence import LocalIntelligence

class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.session.post.return_value.status_code = 200
        self.session.post.return_value.json.return_value = {'message': {'content': 'hello'}}
        self.identity = dict(user_id='U', team_id='T', expected_team='T', administrators={'U'})

    @patch('intelligence.admission', return_value=nullcontext('0'))
    def test_profiles(self, admission):
        for lite, model, ctx, predict in [(True,'llama3.2:latest',2048,32),(False,'primary',4096,256)]:
            engine = LocalIntelligence(model,self.session,lightweight=lite)
            self.assertEqual(engine.answer('hello',{},**self.identity),'hello')
            options = self.session.post.call_args.kwargs['json']['options']
            self.assertEqual((options['num_ctx'],options['num_predict']),(ctx,predict))

    def test_restrictions(self):
        with self.assertRaises(ValueError):
            LocalIntelligence('primary',lightweight=True)
        engine = LocalIntelligence('llama3.2:latest',self.session,lightweight=True)
        for question,evidence in [('hello',{'private':1}),('x'*513,{})]:
            with self.assertRaises(ValueError):
                engine.answer(question,evidence,**self.identity)
        with self.assertRaises(PermissionError):
            engine.answer('hello',{},**dict(self.identity,user_id='other'))
        self.session.post.assert_not_called()

    def test_residency_preserves_pressure_policy(self):
        for lite, model in [(True,'llama3.2:latest'),(False,'primary')]:
            engine = LocalIntelligence(model,self.session,lightweight=lite)
            for admitted in ('5m','30s',0):
                with patch('intelligence.admission',return_value=nullcontext(admitted)):
                    engine.answer('hello',{},**self.identity)
                    expected = '10m' if lite and admitted == '5m' else admitted
                    self.assertEqual(self.session.post.call_args.kwargs['json']['keep_alive'],expected)

    @patch('intelligence.admission', return_value=nullcontext('5m'))
    def test_general_budget_and_truncation(self, admission):
        engine = LocalIntelligence('llama3.2:latest',self.session,lightweight=True)
        self.session.post.return_value.json.return_value = {'message': {'content': 'partial'}, 'done_reason': 'length'}
        result = engine.answer('what is quantum computing',{},**self.identity)
        self.assertIn('generation limit',result)
        request = self.session.post.call_args.kwargs['json']
        self.assertEqual(request['options']['num_predict'],128)
        from intelligence import SYSTEM, LITE_SYSTEM
        self.assertEqual(request['messages'][0]['content'],LITE_SYSTEM)
        self.assertLess(len(LITE_SYSTEM),len(SYSTEM))
