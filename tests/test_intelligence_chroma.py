import unittest
from unittest.mock import create_autospec
from slack_bolt.context.respond import Respond
from chroma import command_tone,COLORS,LABELS
from memory_commands import ACTIONS
from visual_presentation import native_respond

class IntelligenceChromaTests(unittest.TestCase):
    def test_every_memory_action_has_accent(self):
        expected={"learn":"brilliance","master":"brilliance","brilliance":"brilliance","nexus":"nexus","experience":"experience"}
        for action in ACTIONS:
            with self.subTest(action=action):
                tone=command_tone(action+" arbitrary argument")
                self.assertEqual(tone,expected.get(action,"memory"))
                self.assertIn(tone,COLORS)

    def test_private_literal_delivery_and_colors(self):
        for command,tone in [("recall DNS","memory"),("master Linux","brilliance"),("nexus inspect ID","nexus"),("experience evaluate","experience")]:
            with self.subTest(command=command):
                sink=create_autospec(Respond,instance=True)
                native_respond(sink,command_tone(command))(text="<!channel> <https://example.com>\nFailure is literal content.",response_type="ephemeral",mrkdwn=False)
                payload=sink.call_args.kwargs
                self.assertEqual(payload["response_type"],"ephemeral")
                self.assertNotIn("mrkdwn",payload)
                self.assertNotIn("blocks",payload)
                self.assertEqual(payload["attachments"][0]["color"],COLORS[tone])
                blocks=payload["attachments"][0]["blocks"]
                self.assertEqual(blocks[0]["elements"][0]["text"],LABELS[tone])
                self.assertEqual(blocks[1]["text"]["type"],"plain_text")
                self.assertEqual(blocks[1]["text"]["text"],"<!channel> <https://example.com>\nFailure is literal content.")
                self.assertIn("&lt;!channel&gt;",payload["text"])
                self.assertFalse(payload["unfurl_links"])
        self.assertIsNone(command_tone("experienceful unrelated question"))
        self.assertEqual(command_tone("status"),"operational")
        self.assertEqual(command_tone("explain DNS"),"neural")
