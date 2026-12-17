import unittest
from standalone_service_status import service_status
from standalone_catalog import help_text

class ServiceStatusTests(unittest.TestCase):
    def test_query(self):
        r=service_status(lambda: {"status":"running","start_type":"automatic","binpath":"SECRET"})
        self.assertEqual(r.status,"ok")
        self.assertIn("running",r.text)
        self.assertNotIn("SECRET",r.text)
    def test_unknown(self):
        r=service_status(lambda: {"status":"SECRET","start_type":"SECRET"})
        self.assertEqual(r.status,"unavailable")
        self.assertNotIn("SECRET",r.text)
    def test_failure(self):
        def denied(): raise PermissionError("SECRET")
        self.assertEqual(service_status(denied).status,"unavailable")
    def test_dynamic_help(self):
        text=help_text("help all",live=True,projects=True,saved=True)
        self.assertIn("[PROJECT ENABLED] status",text)
        self.assertIn("[LOCAL SERVICE STATE] health -",text)
        self.assertIn("[FULL SERVICE] health inference",text)
        self.assertIn("Saved conversations: enabled",text)
        self.assertLessEqual(len(text),16000)
