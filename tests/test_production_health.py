import unittest
from unittest.mock import patch
from production_health import health_report

class ProductionHealthTests(unittest.TestCase):
    def test_denied(self):
        for user, team in [("member", "T"), ("admin", "other"), ("*", "T")]:
            with self.assertRaises(PermissionError):
                health_report(user=user, team=team, expected_team="T", administrators={"admin", "*"})

    @patch("production_health.windows_service_lines", return_value=["Windows service state: running"])
    @patch("production_health.inventory_path", return_value="fixture.db")
    @patch("production_health.inventory_health", return_value={"state": "fresh"})
    @patch("psutil.cpu_percent", return_value=12.5)
    def test_report(self, cpu, inventory, path, service):
        result = health_report(user="admin", team="T", expected_team="T", administrators={"admin"})
        self.assertIn("CPU: 12.5%", result)
        self.assertIn("Repository inventory: fresh", result)
        self.assertIn("AI engine connectivity: not tested", result)
        self.assertIn("Windows service state: running", result)

    @patch("production_health.inventory_path", side_effect=KeyError("LOCALAPPDATA"))
    @patch("production_health.data_root", side_effect=KeyError("LOCALAPPDATA"))
    def test_missing_runtime_configuration(self, root, path):
        result = health_report(user="admin", team="T", expected_team="T", administrators={"admin"})
        self.assertIn("Repository inventory: unknown", result)
        self.assertIn("Storage: unknown", result)

    def test_service_probe(self):
        from production_health import windows_service_lines
        with patch("psutil.win_service_get", create=True) as get:
            get.return_value.as_dict.return_value = {"status": "running", "start_type": "manual", "username": "private"}
            self.assertEqual(windows_service_lines(), ["Windows service state: running", "Windows service startup: manual"])
            get.assert_called_once_with("PhrexIntelligence")
            get.side_effect = PermissionError()
            self.assertEqual(windows_service_lines(), ["Windows service state: unknown", "Windows service startup: unknown"])
