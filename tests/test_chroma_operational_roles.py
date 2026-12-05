import unittest
from chroma import COLORS, lifecycle_tone, sentinel_delivery_tone
from ci_sentinel_slack_worker import delivery_line
from lifecycle_intelligence import payload

class OperationalRoleTests(unittest.TestCase):
    def test_lifecycle_colors(self):
        for event,tone in (("online","success"),("offline","warning"),("interrupted","critical"),("recovered","success")):
            self.assertEqual(lifecycle_tone(event),tone)
            result=payload(event,"abcdef123456",1,False,1,True)
            self.assertEqual(result["attachments"][0]["color"],COLORS[tone].lower())

    def test_delivery_role_not_repair_status(self):
        self.assertEqual(sentinel_delivery_tone("sent"),"success")
        self.assertIn("SUCCESS | CI Sentinel delivery: sent",delivery_line("delivery","sent"))
        self.assertIn("WARNING | CI Sentinel lifecycle: uncertain",delivery_line("lifecycle","uncertain"))
        self.assertNotIn("recovered",delivery_line("delivery","sent"))
        self.assertNotIn("\\x1b",delivery_line("delivery","sent"))
