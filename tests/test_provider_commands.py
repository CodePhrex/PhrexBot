import unittest
from unittest.mock import patch
from provider_commands import provider_report

class ProviderCommandsTests(unittest.TestCase):
    def test_denial(self):
        with patch("provider_commands.cloud_configuration") as config:
            self.assertEqual(provider_report("providers quota", user="U2", team="T1", expected_team="T1", administrators={"U1"}), "Administrator access required.")
            config.assert_not_called()
    def test_overview(self):
        with patch("provider_commands.cloud_configuration", return_value=("disabled",None)):
            result = provider_report("providers", user="U1", team="T1", expected_team="T1", administrators={"U1"})
            self.assertIn("disabled",result)
            self.assertIn("not tested",result)
    def test_wrong_team(self):
        self.assertEqual(provider_report("providers", user="U1", team="T2", expected_team="T1", administrators={"U1"}), "Administrator access required.")

    @patch.dict("os.environ", {"PHREX_CLOUD_ENABLED":"false"})
    def test_distinct_disabled_reports(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        identity = dict(user="U1", team="T1", expected_team="T1", administrators={"U1"})
        with TemporaryDirectory() as tmp, patch("provider_commands.data_root", return_value=Path(tmp)), patch("provider_commands.cloud_configuration") as config:
            reports = [provider_report(cmd, **identity) for cmd in ("providers", "providers   health", "providers quota", "providers metrics", "providers benchmark")]
            self.assertEqual(len(set(reports)), 5)
            self.assertIn("Groq", reports[0])
            self.assertIn("No active runtime cloud circuits", reports[1])
            self.assertIn("No active runtime cloud quotas", reports[2])
            self.assertIn("No historical observations", reports[3])
            self.assertIn("No eligible", reports[4])
            config.assert_not_called()
