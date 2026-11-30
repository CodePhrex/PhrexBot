import unittest
from visual_presentation import formatted_sections, plain_sections

class HeadingTests(unittest.TestCase):
    def test_heading_and_literal_body(self):
        blocks = formatted_sections("## Gravity\n<!channel> <https://example.com>")
        self.assertEqual(blocks[0]["elements"][0]["elements"][0],
                         {"type":"text","text":"Gravity","style":{"bold":True}})
        self.assertEqual(blocks[1]["text"]["type"], "plain_text")

    def test_fenced_content_stays_literal(self):
        value = "```\n# literal\n```"
        self.assertEqual(formatted_sections(value), plain_sections(value))

    def test_block_limit(self):
        value = "\n".join("# Heading" for _ in range(45))
        self.assertEqual(formatted_sections(value), plain_sections(value))
