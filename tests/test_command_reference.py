import unittest
from html import unescape
from command_reference import GROUPS, help_text, help_blocks, panels, WIDTH
from bot import HELP

class CommandReferenceTests(unittest.TestCase):
    def test_complete_reference(self):
        text = help_text()
        self.assertEqual(HELP, text)
        for title, rows in GROUPS:
            self.assertIn(title, text)
            for syntax, purpose, example, output in rows:
                self.assertIn('/phrex ' + syntax, text)
                self.assertIn('Example: /phrex ' + example, text)
                for value in (purpose, output):
                    normalized=" ".join(line[2:-2].strip() for p in panels() for line in p.splitlines() if line.startswith("| "))
                    self.assertIn(value, normalized)
        self.assertIn('/phrex providers benchmark', text)
        self.assertIn('12-character', text)

    def test_slack_limits(self):
        blocks=help_blocks()
        self.assertLessEqual(len(blocks),50)
        chunks=[]
        for block in blocks:
            self.assertEqual(block["type"],"rich_text")
            text=block["elements"][0]["elements"][0]["text"]
            self.assertLessEqual(len(text),2800)
            chunks.append(text)
        joined="\n".join(chunks)
        self.assertIn("END OF TRANSMISSION",joined)
        for title,rows in GROUPS:
            for syntax,purpose,example,output in rows:
                self.assertIn("/phrex "+syntax,joined)
        self.assertIn("https://codephrex.com",joined)

    def test_ascii_panel_alignment(self):
        for p in panels():
            for line in p.splitlines():
                self.assertEqual(len(line),WIDTH+2)
                self.assertIn(line[0],"+|")
                self.assertEqual(line[0],line[-1])

    def test_colored_help_payload(self):
        from command_reference import help_payload,entry
        from chroma import COLORS
        from visual_presentation import native_respond
        from slack_bolt.context.respond import Respond
        from unittest.mock import create_autospec
        p=help_payload()
        self.assertNotIn("text",p)
        self.assertNotIn("blocks",p)
        self.assertEqual(p["response_type"],"ephemeral")
        self.assertEqual(len(p["attachments"]),len(GROUPS)+1)
        self.assertLessEqual(sum(len(a["blocks"]) for a in p["attachments"]),50)
        expected={"Neural Memory":"memory","Document ingestion":"memory","Knowledge retrieval":"memory","Private knowledge":"neural","Learning objectives":"brilliance","Research review":"brilliance","Brilliance":"brilliance","Neural Nexus":"nexus","Neural Nexus exploration":"nexus","Experiential Intelligence":"experience","Project intelligence":"operational"}
        for (title,rows),a in zip(GROUPS,p["attachments"][1:]):
            self.assertEqual(a["blocks"][0]["text"]["text"],title)
            body="".join(b["text"]["text"] for b in a["blocks"][1:])
            self.assertEqual(body,"\n\n".join(entry(row) for row in rows))
            self.assertEqual(a["fallback"],title+"\n"+body)
            key=title.split(" — ")[0]
            if key in expected:
                self.assertEqual(a["color"],COLORS[expected[key]])
            for b in a["blocks"]:
                self.assertEqual(b["text"]["type"],"plain_text")
                self.assertLessEqual(len(b["text"]["text"]),2900)
        sink=create_autospec(Respond,instance=True)
        native_respond(sink,"neutral")(**p)
        self.assertEqual(sink.call_count,1)
        self.assertEqual(sink.call_args.args,())
        self.assertEqual(sink.call_args.kwargs,p)
