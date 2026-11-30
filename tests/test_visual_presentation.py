import unittest
from visual_presentation import header, plain_sections
from private_presentation import final_payload
from response_attribution import AttributedAnswer

class VisualPresentationTests(unittest.TestCase):
    def test_branded_private_answer(self):
        answer = AttributedAnswer("<!channel> *literal*", "Neural Cloud")
        payload = final_payload(answer, "123456789abc", 0.7)
        self.assertEqual(payload["response_type"], "ephemeral")
        blocks = payload["blocks"]
        self.assertEqual(blocks[0], header("PHREX | Neural Cloud"))
        self.assertEqual(blocks[1]["type"], "divider")
        self.assertEqual(blocks[2]["text"], {"type": "plain_text", "text": str(answer)})
        self.assertEqual(blocks[-1]["elements"][0]["text"], "Neural Cloud | Ref 9abc | Elapsed: 0.7s")

    def test_plain_errors_and_bounds(self):
        self.assertEqual(final_payload("Unavailable", "abcd", 0)["blocks"][0]["type"], "section")
        self.assertEqual(len(plain_sections("a" * 12000)), 5)
        for value in ("", " ", "a" * 12001, None):
            with self.assertRaises(ValueError):
                plain_sections(value)
        with self.assertRaises(ValueError):
            header("a" * 151)
