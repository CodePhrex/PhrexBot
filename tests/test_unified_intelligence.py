import unittest
from unittest.mock import patch
from provider_commands import provider_report

class DashboardTests(unittest.TestCase):
    def test_denied(self):
        self.assertEqual(provider_report("providers dashboard",user="X",team="T",expected_team="T",administrators={"U"}),"Administrator access required.")
    def test_disabled(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as root, patch("provider_commands.data_root",return_value=Path(root)), patch.dict("os.environ",{"PHREX_CLOUD_ENABLED":"false","PHREX_NEURAL_LITE_ENABLED":"false"}):
            result=provider_report("providers dashboard",user="U",team="T",expected_team="T",administrators={"U"})
        for phrase in ("Unified Intelligence Dashboard","Configuration: disabled","adapter foundations only","Historical performance","Inference timing"):
            self.assertIn(phrase,result)
