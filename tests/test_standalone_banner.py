import re
import unittest
from standalone_telemetry import banner

class BannerTests(unittest.TestCase):
    def test_aligned_frame(self):
        for color in (False,True):
            rows=banner("llama3.2:latest",128,"2m",color=color).splitlines()[:5]
            plain=[re.sub(r"\x1b\[[0-9;]*m","",row) for row in rows]
            self.assertEqual(len(set(map(len,plain))),1)
            self.assertTrue(all(row.startswith("║") and row.endswith("║") for row in plain[1:4]))
            self.assertEqual(plain[0][1:-1],"═"*42)
            self.assertEqual(plain[-1][1:-1],"═"*42)
            self.assertEqual(any("\x1b" in row for row in rows),color)
