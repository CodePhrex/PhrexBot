import unittest
from unittest.mock import Mock
from chroma import accent, command_tone, COLORS
from visual_presentation import plain_sections, native_respond
from private_presentation import circuit_final_payload
from response_attribution import AttributedAnswer

class ChromaTests(unittest.TestCase):
    def test_accent_keeps_ephemeral_scope_and_literal_text(self):
        original = {"text":"<!channel>", "blocks":plain_sections("<!channel>"),"response_type":"ephemeral","mrkdwn":False}
        output = accent(original,"neural")
        self.assertEqual(output["response_type"],"ephemeral")
        self.assertFalse(output["mrkdwn"])
        self.assertEqual(output["attachments"][0]["color"],COLORS["neural"])
        self.assertEqual(output["attachments"][0]["blocks"][1:],original["blocks"])
        self.assertIn("blocks",original)
        self.assertNotIn("attachments",original)
        self.assertIs(accent(output,"critical"),output)

    def test_interactive_and_rich_blocks_preserved(self):
        for block in ({"type":"actions","elements":[]},{"type":"section","accessory":{"type":"button"}},{"type":"rich_text","elements":[]}):
            payload = {"text":"answer","blocks":[block]}
            self.assertIs(accent(payload,"operational"),payload)

    def test_native_delivery(self):
        target = Mock()
        native_respond(target,"critical")(text="Not authorized.",response_type="ephemeral")
        payload = target.call_args.kwargs
        self.assertEqual(payload["attachments"][0]["color"],COLORS["critical"])
        self.assertEqual(payload["response_type"],"ephemeral")
        self.assertFalse(payload["mrkdwn"])

    def test_attributed_neural_answer(self):
        payload = circuit_final_payload(AttributedAnswer("Plain answer","Neural Core"),"abcdef123456",1)
        self.assertEqual(payload["attachments"][0]["color"],COLORS["neural"])
        self.assertEqual(type(payload["text"]), str)
        self.assertEqual(payload["text"], "Plain answer")
        self.assertIn("Plain answer", str(payload["attachments"]))
        self.assertEqual(payload["response_type"],"ephemeral")

    def test_tone_is_not_inferred_from_untrusted_answer(self):
        self.assertEqual(command_tone("status project"),"operational")
        self.assertEqual(command_tone("help"),"neutral")
        self.assertIsNone(command_tone("system offline critical"))
        payload = {"text":"critical","blocks":plain_sections("critical")}
        self.assertIs(accent(payload,"unknown"),payload)
