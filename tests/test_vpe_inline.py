import unittest
from visual_presentation import body_sections, inline_elements, plain_sections

class InlineTests(unittest.TestCase):
    def test_styles(self):
        result = inline_elements("**Gravity** and `g`")
        self.assertEqual(result[0]["style"], {"bold": True})
        self.assertEqual(result[-1]["style"], {"code": True})

    def test_bullets_are_literal(self):
        result = body_sections("- <!channel>\n- **Mass**")
        bullets = result[0]["elements"][0]
        self.assertEqual(bullets["type"], "rich_text_list")
        self.assertEqual(bullets["elements"][0]["elements"][0], {"type":"text","text":"<!channel>"})

    def test_fallback(self):
        value = "plain text"
        self.assertEqual(body_sections(value), plain_sections(value))
        value = "```\n**literal**\n```"
        self.assertEqual(body_sections(value), plain_sections(value))
