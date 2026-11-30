import unittest
from unittest.mock import patch
from production_health import health_report

class ProductionHealthTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.dict("os.environ", {"GITHUB_TOKEN": ""})
        patcher.start()
        self.addCleanup(patcher.stop)
        recovery = patch("production_health.recovery_lines", return_value=["Recovery configuration: unknown"])
        recovery.start()
        self.addCleanup(recovery.stop)

    def test_denied(self):
        for user, team in [("member", "T"), ("admin", "other"), ("*", "T")]:
            with self.assertRaises(PermissionError):
                health_report(user=user, team=team, expected_team="T", administrators={"admin", "*"})

    @patch("production_health.readiness", return_value={"state": "model_listed"})
    @patch("production_health.windows_service_lines", return_value=["Windows service state: running"])
    @patch("production_health.inventory_path", return_value="fixture.db")
    @patch("production_health.inventory_health", return_value={"state": "fresh"})
    @patch("psutil.cpu_percent", return_value=12.5)
    def test_report(self, cpu, inventory, path, service, ready):
        result = health_report(user="admin", team="T", expected_team="T", administrators={"admin"})
        self.assertIn("CPU: 12.5%", result)
        self.assertIn("Repository inventory: fresh", result)
        self.assertIn("AI engine connectivity: responsive", result)
        self.assertIn("Windows service state: running", result)

    @patch("production_health.readiness", return_value={"state": "disabled"})
    @patch("production_health.inventory_path", side_effect=KeyError("LOCALAPPDATA"))
    @patch("production_health.data_root", side_effect=KeyError("LOCALAPPDATA"))
    def test_missing_runtime_configuration(self, root, path, ready):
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

    def test_ai_states(self):
        from production_health import ai_engine_lines
        for state, expected in [("model_listed", "available"), ("model_missing", "missing"), ("disabled", "disabled"), ("unavailable", "unknown"), ("invalid_response", "unknown")]:
            with patch("production_health.readiness", return_value={"state": state}):
                lines = ai_engine_lines()
                self.assertIn("AI model availability: " + expected, lines)
                self.assertIn("AI inference: not tested", lines)
                self.assertEqual(any("duration:" in line for line in lines), state != "disabled")

    @patch("production_health.requests.get")
    def test_github_health(self, get):
        from production_health import github_health_lines
        self.assertEqual(github_health_lines(), ["GitHub connectivity: not configured"])
        get.assert_not_called()
        with patch.dict("os.environ", {"GITHUB_TOKEN": "secret"}):
            get.return_value.status_code = 200
            get.return_value.json.return_value = {"resources": {"core": {"remaining": 49, "limit": 50}}}
            self.assertIn("GitHub core quota: 49/50", github_health_lines())
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            get.return_value.status_code = 403
            self.assertEqual(github_health_lines(), ["GitHub connectivity: HTTP 403"])

    def test_health_classification(self):
        from production_health import health_classification
        self.assertEqual(health_classification(["Windows service state: stopped"]), "critical")
        self.assertIn("degraded", health_classification(["AI model availability: missing"]))
        self.assertIn("partially verified", health_classification([]))

    def test_recovery_parser(self):
        from production_health import parse_recovery
        base = "SERVICE_NAME: PhrexIntelligence\n RESET_PERIOD (in seconds) : 0\n REBOOT_MESSAGE :\n COMMAND_LINE :\n"
        self.assertEqual(parse_recovery(base), "not configured")
        self.assertEqual(parse_recovery(base + " FAILURE_ACTIONS : RESTART -- Delay = 30000 milliseconds.\n NONE\n"), "restart configured")
        self.assertEqual(parse_recovery(base + " FAILURE_ACTIONS : NONE\n"), "no restart configured")
        self.assertEqual(parse_recovery(base + " FAILURE_ACTIONS : unexpected\n"), "unknown")
        self.assertEqual(parse_recovery("unrecognized"), "unknown")
