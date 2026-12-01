import unittest
from unittest.mock import Mock
from ci_sentinel_slack_worker import acceptance
from ci_sentinel_outbox import CHANNEL

class AcceptanceTests(unittest.TestCase):
    def test_labeled_delivery(self):
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"123.456"})
        self.assertEqual(acceptance(send),0)
        send.assert_called_once()
        channel,message=send.call_args.args
        self.assertEqual(channel,CHANNEL)
        self.assertIn("ACCEPTANCE TEST",message)
        self.assertIn("No CI failure",message)
    def test_wrong_channel(self):
        self.assertEqual(acceptance(Mock(return_value={"ok":True,"channel":"wrong","ts":"123"})),1)
    def test_missing_receipt(self):
        self.assertEqual(acceptance(Mock(return_value={"ok":True,"channel":CHANNEL})),1)
    def test_transport_error(self):
        send=Mock(side_effect=RuntimeError("transport"))
        self.assertEqual(acceptance(send),1)
        send.assert_called_once()
