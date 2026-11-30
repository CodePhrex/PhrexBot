import unittest
from renderer import blocks, workflow_links

class ProjectNavigationTests(unittest.TestCase):
    def test_status_links(self):
        url = "https://github.com/CodePhrex/Demo"
        row = next(b for b in blocks(f"demo: Open pull requests present | {url}", "status") if "accessory" in b)
        self.assertIn(f"<{url}/pulls|Pull requests>", row["text"]["text"])
        self.assertIn(f"<{url}/actions|CI workflows>", row["text"]["text"])

    def test_scope(self):
        for url in ("https://github.com/Other/Demo", "https://evil.example/Demo", "https://github.com/CodePhrex/.."):
            self.assertEqual(workflow_links(url, "", "status"), "")
        self.assertEqual(workflow_links("https://github.com/CodePhrex/Demo", "", "help"), "")
