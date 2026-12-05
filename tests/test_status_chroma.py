import unittest
from unittest.mock import create_autospec
from slack_bolt.context.respond import Respond
from renderer import status_payload
from visual_presentation import native_respond
from chroma import COLORS

class StatusChromaTests(unittest.TestCase):
    def test_status_color_navigation_summary_and_private_delivery(self):
        report="CODEPHREX | COMMAND CENTER\nalpha: Open pull requests present | https://github.com/CodePhrex/Alpha\nbeta: No open pull requests | https://github.com/CodePhrex/Beta\ngamma: Data unavailable"
        for command in ("status","STATUS alpha","status alpha"):
            p=status_payload(report,command)
            self.assertNotIn("text",p)
            self.assertEqual(p["response_type"],"ephemeral")
            a=p["attachments"][0]
            self.assertEqual(a["color"],COLORS["operational"])
            self.assertEqual(a["fallback"],report)
            self.assertLessEqual(len(a["blocks"]),50)
            self.assertFalse(any("accessory" in x for x in a["blocks"]))
            content=str(a["blocks"])
            for fragment in ("Open PRs present","No open PRs","Other / unavailable","https://github.com/CodePhrex/Alpha|Open repository","https://github.com/CodePhrex/Alpha/pulls|Pull requests","https://github.com/CodePhrex/Alpha/actions|CI workflows"):
                self.assertIn(fragment,content)
            sink=create_autospec(Respond,instance=True)
            native_respond(sink,"operational")(**p)
            self.assertEqual(sink.call_args.kwargs,p)

    def test_unknown_project_and_untrusted_content(self):
        p=status_payload("Unknown project. Available: alpha","status missing")
        self.assertEqual(p["attachments"][0]["color"],COLORS["operational"])
        p=status_payload("alpha: <!channel> | https://github.com/CodePhrex/Alpha","status")
        self.assertNotIn("<!channel>",str(p["attachments"][0]["blocks"]))
        with self.assertRaises(ValueError):
            status_payload("test","builds")
