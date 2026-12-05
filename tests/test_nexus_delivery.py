import unittest
from unittest.mock import Mock
from visual_presentation import native_respond
from private_presentation import circuit_final_payload
from response_attribution import AttributedAnswer

class NexusDeliveryTests(unittest.TestCase):
    def test_operational_payload_reaches_slack_unchanged(self):
        answer = AttributedAnswer("lab: Latest workflow: success; open PRs present | https://github.com/CodePhrex/DroidLab", "Operational Intelligence")
        payload = circuit_final_payload(answer, "abcdef123456", 2.2)
        sink = Mock()
        native_respond(sink)(**payload)
        sink.assert_called_once_with(**payload)
        self.assertNotIn("https://codephrex.com", str(sink.call_args.kwargs))
        self.assertNotIn("END OF TRANSMISSION", str(sink.call_args.kwargs))
        self.assertTrue(any("accessory" in block for block in payload["blocks"]))

    def test_unstructured_error_remains_literal_and_private(self):
        sink = Mock()
        native_respond(sink)(text="<!channel> unavailable", response_type="ephemeral")
        payload = sink.call_args.kwargs
        self.assertNotIn("mrkdwn", payload)
        self.assertEqual(payload["text"], "&lt;!channel&gt; unavailable")
        self.assertEqual(payload["blocks"][0]["text"]["type"], "plain_text")
        self.assertEqual(payload["response_type"], "ephemeral")

    def test_real_bolt_signature_accepts_private_reply(self):
        from unittest.mock import create_autospec
        from slack_bolt.context.respond import Respond
        sink = create_autospec(Respond, instance=True)
        native_respond(sink)(text="<!channel> memory", response_type="ephemeral", mrkdwn=False)
        payload = sink.call_args.kwargs
        self.assertNotIn("mrkdwn", payload)
        self.assertEqual(payload["blocks"][0]["text"]["text"], "<!channel> memory")
        self.assertEqual(payload["response_type"], "ephemeral")
