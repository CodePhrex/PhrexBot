import json
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch
from lifecycle_intelligence import Lifecycle, CHANNEL, payload, verified
from shutdown_contract import run_cooperative

class LifecycleTests(unittest.TestCase):
    def client(self):
        client = Mock()
        client.auth_test.return_value = {"team_id":"T123"}
        client.conversations_info.return_value = {"channel":{"id":CHANNEL,"name":"phrex-logs",
            "is_private":True,"is_member":True,"is_shared":False,"is_ext_shared":False,"is_archived":False}}
        return client

    @patch.dict("os.environ", {"PHREX_LOG_CHANNEL":CHANNEL})
    def test_start_stop_and_persistent_recovery(self):
        client = self.client()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            lifecycle = Lifecycle(client,"T123",True,5,True,Mock(),folder=path)
            lifecycle.connected()
            lifecycle.connected()
            self.assertEqual(client.chat_postMessage.call_count,1)
            self.assertIn("SYSTEM ONLINE",client.chat_postMessage.call_args.kwargs["attachments"][0]["fallback"])
            lifecycle.finished(True)
            self.assertIn("SYSTEM OFFLINE",client.chat_postMessage.call_args.kwargs["attachments"][0]["fallback"])
            self.assertEqual(json.loads(lifecycle.path.read_text())["state"],"offline")
            other = Lifecycle(client,"T123",True,5,True,Mock(),folder=path)
            self.assertFalse(other.previous_unclean)
            third = Lifecycle(client,"T123",True,5,True,Mock(),folder=path)
            third.connected()
            self.assertIn("SYSTEM RECOVERED",client.chat_postMessage.call_args.kwargs["attachments"][0]["fallback"])

    @patch.dict("os.environ", {"PHREX_LOG_CHANNEL":CHANNEL})
    def test_shared_destination_denied(self):
        client = self.client()
        client.conversations_info.return_value["channel"]["is_shared"] = True
        with tempfile.TemporaryDirectory() as folder:
            life = Lifecycle(client,"T123",False,0,True,Mock(),folder=Path(folder))
            life.connected()
            life.finished(False)
        client.chat_postMessage.assert_not_called()

    def test_connect_hook_after_connect_before_close(self):
        requested = Event()
        calls = []
        handler = Mock()
        handler.connect.side_effect = lambda: calls.append("connect")
        handler.close.side_effect = lambda: calls.append("close")
        def connected():
            calls.append("online")
            requested.set()
        run_cooperative(lambda:handler,(),requested,on_connected=connected)
        self.assertEqual(calls,["connect","online","close"])

    def test_failed_connect_no_online_hook(self):
        handler = Mock()
        handler.connect.side_effect = RuntimeError()
        callback = Mock()
        with self.assertRaises(RuntimeError):
            run_cooperative(lambda:handler,(),Event(),on_connected=callback)
        callback.assert_not_called()

    def test_payload_does_not_claim_provider_readiness(self):
        result = payload("online","abcdef123456",2,True,5,True)
        self.assertIn("readiness untested",str(result))
        self.assertNotIn("abcdef123456",str(result))
        self.assertEqual(result["attachments"][0]["color"],"#22c55e")

    def test_single_visible_notification_and_accessible_fallback(self):
        from slack_sdk.web import WebClient
        from unittest.mock import create_autospec
        for event in ("online","offline","interrupted","recovered"):
            with self.subTest(event=event):
                result=payload(event,"abcdef123456",2,True,5,True)
                self.assertNotIn("text",result)
                self.assertNotIn("blocks",result)
                self.assertEqual(len(result["attachments"]),1)
                attachment=result["attachments"][0]
                blocks=attachment["blocks"]
                self.assertEqual(sum(b["type"]=="header" for b in blocks),1)
                self.assertEqual(len(blocks),3)
                title=blocks[0]["text"]["text"]
                description=blocks[1]["text"]["text"]
                self.assertEqual(attachment["fallback"].count(title),1)
                self.assertEqual(attachment["fallback"].count(description),1)
                for field in blocks[2]["fields"]:
                    self.assertIn(field["text"],attachment["fallback"])
                self.assertNotIn("abcdef123456",str(result))
                self.assertFalse(result["unfurl_links"])
                sink=create_autospec(WebClient,instance=True)
                sink.chat_postMessage(channel=CHANNEL,**result)
