import unittest
from unittest.mock import patch
from production_health import health_report

class ProductionHealthTests(unittest.TestCase):
    def test_denied(self):
        for user, team in [("member", "T"), ("admin", "other"), ("*", "T")]:
            with self.assertRaises(PermissionError):
                health_report(user=user, team=team, expected_team="T", administrators={"admin", "*"})

    @patch("production_health.inventory_health", return_value={"state": "fresh"})
    @patch("psutil.cpu_percent", return_value=12.5)
    def test_report(self, cpu, inventory):
        result = health_report(user="admin", team="T", expected_team="T", administrators={"admin"})
        self.assertIn("CPU: 12.5%", result)
        self.assertIn("Repository inventory: fresh", result)
        self.assertIn("AI engine connectivity: not tested", result)
        self.assertIn("Windows service state: not tested", result)
