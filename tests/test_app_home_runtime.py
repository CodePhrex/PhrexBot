import unittest
from unittest.mock import Mock
from app_home import register_home

class HomeRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.app=Mock()
        self.client=Mock()
        self.logger=Mock()
        self.client.views_publish.return_value={"ok":True}
        register_home(self.app,"T1",{"U1","U2"},{"U1"})
        self.handle=self.app.event.return_value.call_args.args[0]

    def event(self,user="U2",team="T1",tab="home",**extra):
        self.handle({"team_id":team,"event":{"type":"app_home_opened","user":user,"tab":tab,**extra}},self.client,self.logger)

    def test_member_and_admin(self):
        self.event()
        self.assertEqual(self.client.views_publish.call_args.kwargs["user_id"],"U2")
        self.assertNotIn("/phrex dashboard",str(self.client.views_publish.call_args.kwargs["view"]))
        self.event(user="U1")
        self.assertIn("/phrex dashboard",str(self.client.views_publish.call_args.kwargs["view"]))

    def test_rejected_events(self):
        self.event(user="U3")
        self.event(team="T2")
        self.event(tab="messages")
        self.event(user="*")
        self.event(bot_id="B1")
        self.event(user=None)
        self.client.views_publish.assert_not_called()

    def test_safe_failure(self):
        self.client.views_publish.side_effect=RuntimeError("private exception")
        self.event()
        self.logger.warning.assert_called_once_with("Phrex Home publication unavailable")

    def test_link_acknowledgement(self):
        self.assertEqual([c.args[0] for c in self.app.action.call_args_list],["home_github","home_slack_help"])
        ack=Mock()
        self.app.action.return_value.call_args.args[0](ack)
        ack.assert_called_once_with()
