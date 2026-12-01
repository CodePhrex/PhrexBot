import unittest
from unittest.mock import Mock
from ci_sentinel_lifecycle import message,notify,LABELS
from ci_sentinel_outbox import CHANNEL

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.key=("CodePhrex/PhrexBot",123,1,"a"*40)

    def test_all_states(self):
        for state,label in LABELS.items():
            body=message(*self.key,state)
            self.assertIn(label,body)
            self.assertIn("https://github.com/CodePhrex/PhrexBot/actions/runs/123",body)
            self.assertNotIn("a"*40,body)

    def test_invalid_scope(self):
        send=Mock()
        self.assertEqual(notify(send,"Other/Repo",123,1,"a"*40,"dispatched"),"rejected")
        send.assert_not_called()

    def test_invalid_identity(self):
        for key in ((self.key[0],True,1,self.key[3]),(self.key[0],123,0,self.key[3]),
                    (self.key[0],123,1,"invalid")):
            self.assertIsNone(message(*key,"dispatched"))
        self.assertIsNone(message(*self.key,"arbitrary text"))

    def test_delivery(self):
        send=Mock(return_value={"ok":True,"channel":CHANNEL,"ts":"1.2"})
        self.assertEqual(notify(send,*self.key,"review_required"),"sent")
        send.assert_called_once_with(CHANNEL,message(*self.key,"review_required"))

    def test_wrong_channel(self):
        self.assertEqual(notify(Mock(return_value={"ok":True,"channel":"wrong","ts":"1"}),*self.key,"blocked"),"uncertain")

    def test_ambiguous(self):
        for send in (Mock(side_effect=OSError),Mock(return_value=None),Mock(return_value={"ok":True})):
            self.assertEqual(notify(send,*self.key,"uncertain"),"uncertain")
            send.assert_called_once()

    def test_rate_limit(self):
        send=Mock(return_value={"ok":False,"error":"ratelimited"})
        self.assertEqual(notify(send,*self.key,"blocked"),"rate_limited")
        send.assert_called_once()
