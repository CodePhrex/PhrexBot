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
