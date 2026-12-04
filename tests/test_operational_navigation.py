import unittest
from private_presentation import circuit_final_payload
from response_attribution import AttributedAnswer

class OperationalNavigationTests(unittest.TestCase):
    def payload(self,text,tier="Operational Intelligence"):
        return circuit_final_payload(AttributedAnswer(text,tier),"abcdef123456",1.5)

    def test_verified_links_and_colors(self):
        report="CODEPHREX | COMMAND CENTER\nalpha: Latest workflow: success; no open PRs | https://github.com/CodePhrex/Alpha\nbeta: Latest workflow: failure; open PRs present | https://github.com/CodePhrex/Beta\ngamma: Latest workflow: in_progress; no open PRs | https://github.com/CodePhrex/Gamma\ndelta: Data unavailable"
        p=self.payload(report)
        self.assertEqual(p["response_type"],"ephemeral")
        self.assertEqual(p["text"],report)
        rows=[b for b in p["blocks"] if "accessory" in b]
        self.assertEqual(len(rows),3)
        for row,color in zip(rows,(":large_green_circle:",":red_circle:",":large_yellow_circle:")):
            self.assertTrue(row["text"]["text"].startswith(color))
            self.assertTrue(row["text"]["verbatim"])
            url=row["accessory"]["url"]
            for suffix in ("","/pulls","/actions","/releases"):
                self.assertIn("<"+url+suffix+"|",row["text"]["text"])
        self.assertNotIn("https://codephrex.com",str(p["blocks"]))
        self.assertNotIn("END OF TRANSMISSION",str(p["blocks"]))
        self.assertEqual(p["blocks"][0]["text"]["text"], "PHREX Intelligence")
        self.assertIn("Repositories: 3", str(p["blocks"]))
        self.assertIn("Passed: 1", str(p["blocks"]))
        self.assertIn("Failed: 1", str(p["blocks"]))
        self.assertIn("Pending: 1", str(p["blocks"]))
        self.assertIn("Ref 3456",str(p["blocks"][-1]))

    def visible_blocks(self, payload):
        return payload.get("blocks", []) + [b for a in payload.get("attachments", []) for b in a.get("blocks", [])]

    def test_untrusted_text_stays_literal(self):
        for line in ("x: success | https://evil.example/CodePhrex/Alpha",
                     "x: success | https://github.com/CodePhrex/..",
                     "x: success | https://github.com/CodePhrex/Alpha?x=1"):
            self.assertFalse(any("accessory" in b for b in self.visible_blocks(self.payload(line))))
        line="x: <!channel> | https://github.com/CodePhrex/Alpha"
        self.assertNotIn("<!channel>",str(self.payload(line)["blocks"]))
        self.assertFalse(any("accessory" in b for b in self.visible_blocks(self.payload(line,"Neural Core"))))

    def test_report_budget(self):
        report="\n".join("x: Latest workflow: success | https://github.com/CodePhrex/Alpha" for _ in range(100))
        p=self.payload(report)
        self.assertLessEqual(len(p["blocks"]),50)
        self.assertIn("Additional rows omitted",str(p["blocks"]))
        self.assertEqual(p["text"],report)

    def test_blank_lines_and_unknown(self):
        p = self.payload("CODEPHREX | COMMAND CENTER\n\nx: Latest workflow: No workflow runs returned; open PRs present | https://github.com/CodePhrex/Alpha")
        self.assertIn("Unknown: 1", str(p["blocks"]))
        self.assertIn(":white_circle:", str(p["blocks"]))
