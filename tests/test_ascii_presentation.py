import unittest
from unittest.mock import Mock
from ascii_presentation import present, wrap_respond, connect, _literal
from command_reference import help_blocks

class AsciiPresentationTests(unittest.TestCase):
    def test_plain_private_response(self):
        value="<@U123> <!channel> ```\n  code"
        payload=present(dict(text=value,response_type="ephemeral"))
        self.assertEqual(payload["text"],value)
        self.assertEqual(payload["response_type"],"ephemeral")
        rendered=payload["blocks"][1]["elements"][0]["elements"][0]["text"]
        for line in value.splitlines():
            self.assertIn(line,rendered)
    def test_preserve_actions(self):
        block={"type":"actions","elements":[{"type":"button","action_id":"open_repository_1"}]}
        result=present(dict(text="example",blocks=[block],response_type="ephemeral"))
        self.assertEqual(result["blocks"][1],block)
    def test_help_unchanged(self):
        original=dict(text="help",blocks=help_blocks(),response_type="ephemeral")
        self.assertEqual(present(original),original)
    def test_full_block_budget(self):
        original=dict(text="example",blocks=[{"type":"divider"}]*50)
        self.assertEqual(present(original),original)
    def test_wrapped_response(self):
        respond=Mock()
        wrap_respond(respond)(text="hello",response_type="ephemeral")
        self.assertEqual(respond.call_args.kwargs["response_type"],"ephemeral")
        self.assertIn("END OF TRANSMISSION", "\n".join(_literal(b) for b in respond.call_args.kwargs["blocks"]))
    def test_long_content_preserved(self):
        value="A"*10000
        result=present(dict(text=value))
        self.assertEqual("".join(b["elements"][0]["elements"][0]["text"] for b in result["blocks"][1:]),value)

    def test_plain_section_converted(self):
        section={"type":"section","text":{"type":"plain_text","text":"Status: Running"}}
        result=present(dict(text="Status: Running",blocks=[section]))
        self.assertEqual(result["blocks"][1]["type"],"rich_text")
        rendered=result["blocks"][1]["elements"][0]["elements"][0]["text"]
        self.assertIn("| Status: Running",rendered)
        self.assertTrue(rendered.startswith("+"))

    def test_section_accessory_preserved(self):
        section={"type":"section","text":{"type":"plain_text","text":"Repository"},"accessory":{"type":"button","action_id":"open_repository_1"}}
        self.assertEqual(present(dict(text="Repository",blocks=[section]))["blocks"][1],section)

    def test_idempotent(self):
        payload=present(dict(text="hello"))
        self.assertEqual(present(payload),payload)

    def test_unicode_and_code_preserved(self):
        value="  indented code\n状态: 正常\n\tkeep tab"
        result=present(dict(text=value))
        self.assertEqual(result["text"],value)
        rendered=result["blocks"][1]["elements"][0]["elements"][0]["text"]
        for line in value.splitlines():
            self.assertIn(line,rendered)

    def test_connected_console_idempotent(self):
        payload=connect(dict(text="hello",response_type="ephemeral"))
        self.assertEqual(connect(payload),payload)
        self.assertEqual(payload["response_type"],"ephemeral")
        self.assertIn("hello", "\n".join(_literal(b) for b in payload["blocks"]))

    def test_connected_controls(self):
        action={"type":"actions","elements":[{"type":"button","action_id":"open_repository_1"}]}
        result=connect(dict(text="example",blocks=[action]))
        self.assertIn(action,result["blocks"])
        self.assertTrue(all(len(_literal(b))<=2800 for b in result["blocks"]))

    def test_help_not_rewrapped(self):
        payload=dict(text="help",blocks=help_blocks(),response_type="ephemeral")
        self.assertEqual(connect(payload),payload)
