import unittest
from inference_telemetry import log_completion

class TimingLogTests(unittest.TestCase):
    def test_numeric_only(self):
        with self.assertLogs('phrex.audit',level='INFO') as logs:
            log_completion(dict(total_duration=3000000000,load_duration=1000000000,eval_duration=1000000000,eval_count=20,done_reason='length',message={'content':'PRIVATE'}),True)
        self.assertIn('Neural Lite; total 3000ms; load 1000ms',logs.output[0])
        self.assertIn('20.0 tokens/s',logs.output[0])
        self.assertIn('length limit',logs.output[0])
        self.assertNotIn('PRIVATE',logs.output[0])
    def test_stream_logs_numeric_only(self):
        from streaming import collect_stream
        with self.assertLogs('phrex.audit', level='INFO') as logs:
            result = collect_stream([b'{"message":{"content":"Private response"},"done":true,"done_reason":"stop","total_duration":50000000000,"load_duration":1500000000,"prompt_eval_duration":1000000000,"eval_duration":47000000000,"eval_count":65}'], on_complete=lambda frame: log_completion(frame, True))
        self.assertEqual(result, 'Private response')
        self.assertIn('Neural Lite; total 50000ms; load 1500ms', logs.output[0])
        self.assertIn('1.4 tokens/s', logs.output[0])
        self.assertNotIn('Private response', logs.output[0])

    def test_unknown_reason(self):
        with self.assertLogs('phrex.audit',level='INFO') as logs:
            log_completion({'done_reason':'PRIVATE','total_duration':True},False)
        self.assertIn('completion unknown',logs.output[0])
        self.assertNotIn('PRIVATE',logs.output[0])
