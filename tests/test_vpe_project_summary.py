import unittest
from renderer import status_summary, blocks

class ProjectSummaryTests(unittest.TestCase):
    def test_counts(self):
        rows = ["A: Open pull requests present | https://github.com/CodePhrex/A",
                "B: No open pull requests | https://github.com/CodePhrex/B",
                "C: Data unavailable",
                "D: Unknown | https://github.com/CodePhrex/D"]
        summary = status_summary(rows)
        self.assertEqual([f["text"].split("\n")[-1] for f in summary["fields"]], ["4","1","1","2"])
        self.assertEqual(blocks("\n".join(rows), "status")[2], summary)

    def test_no_inference(self):
        self.assertIsNone(status_summary(["No projects configured"]))
        self.assertFalse(any("fields" in b for b in blocks("No projects configured", "status")))
