import unittest
from streaming import collect_stream

class StreamTests(unittest.TestCase):
    def test_complete(self):
        chunks = []
        self.assertEqual(collect_stream([b'{"message":{"content":"Hello "}}', b'{"message":{"content":"world"},"done":true}'], chunks.append), "Hello world")
        self.assertEqual(chunks, ["Hello ", "world"])

    def test_terminal_timing_callback_and_length_limit(self):
        from unittest.mock import Mock
        done = Mock()
        result = collect_stream([b'{"message":{"content":"partial"},"done":true,"done_reason":"length","total_duration":55000000000,"load_duration":2000000000,"eval_count":15}'], on_complete=done)
        self.assertIn('partial', result)
        self.assertIn('generation limit', result)
        done.assert_called_once()
        self.assertEqual(done.call_args.args[0]['total_duration'], 55000000000)

    def test_terminal_callback_only_after_valid_result(self):
        from unittest.mock import Mock
        done = Mock()
        with self.assertRaises(RuntimeError):
            collect_stream([b'{"message":{"content":""},"done":true,"total_duration":300000000}'], on_complete=done)
        done.assert_not_called()

    def test_incomplete(self):
        with self.assertRaises(RuntimeError):
            collect_stream([b'{"message":{"content":"partial"}}'])

    def test_error(self):
        with self.assertRaises(RuntimeError):
            collect_stream([b'{"error":"failed"}'])

    def test_limit(self):
        with self.assertRaises(ValueError):
            collect_stream([b'{"message":{"content":"hello"},"done":true}'], limit=3)
