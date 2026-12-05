import unittest
from brilliance_curriculum import preview,LINUX

class CurriculumTests(unittest.TestCase):
    def test_linux_preview(self):
        result=preview(" Linux ")
        self.assertIn("6 domains | 24 objectives",result)
        self.assertIn("Preview only. No objectives queued.",result)
        self.assertEqual(len({item for _,items in LINUX for item in items}),24)

    def test_unknown(self):
        self.assertEqual(preview("unknown"),"No reviewed curriculum available for this subject.")
        self.assertEqual(preview(None),"No reviewed curriculum available for this subject.")
