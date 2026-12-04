import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from unittest.mock import Mock, patch
import async_inference as engine
from execution_registry import ExecutionRegistry
from queue_analytics import AdmissionWindow
from natural import NaturalRouter

class PerformanceContractTests(unittest.TestCase):
    def test_operational_report_without_model_or_progress_spam(self):
        report = Mock(return_value='alpha: Latest workflow: success\nbeta: Data unavailable')
        replies = Mock()
        pool = ThreadPoolExecutor(max_workers=1)
        with patch('natural.LocalIntelligence') as ai, patch('natural.configured_cloud') as cloud:
            router = NaturalRouter('local','T',{'U'},{'alpha':'CodePhrex/A','beta':'CodePhrex/B'},'test',report)
            router.gate = Mock()
            with patch.multiple(engine,_pool=pool,_slots=BoundedSemaphore(3),registry=ExecutionRegistry(),admissions=AdmissionWindow()), patch.object(engine,'record_execution'):
                try:
                    engine.submit_inference(router,'What is the status of my projects?',{'team_id':'T','user_id':'U'},replies,Mock())
                finally:
                    pool.shutdown(wait=True)
            ai.return_value.answer.assert_not_called()
            cloud.return_value.answer.assert_not_called()
            self.assertEqual(replies.call_count, 2)
            progress = replies.call_args_list[0].kwargs
            self.assertEqual(progress['response_type'], 'ephemeral')
            self.assertIn('Retrieving GitHub intelligence', progress['text'])
            payload = replies.call_args.kwargs
            self.assertEqual(payload['response_type'],'ephemeral')
            self.assertIn('beta: Data unavailable',payload['text'])
            self.assertEqual(payload['attachments'][0]['color'], '#006CFF')
            self.assertRegex(payload['attachments'][0]['blocks'][-1]['elements'][0]['text'],r'^Operational Intelligence \| Ref [0-9a-f]{4} \| Elapsed:')
