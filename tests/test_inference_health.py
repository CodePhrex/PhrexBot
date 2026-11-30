import unittest
from unittest.mock import patch as admission_patch, Mock as AdmissionMock
import tempfile
from pathlib import Path
from unittest.mock import patch
from inference_health import probe

class InferenceHealthTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        mock = patch("inference_health.observation_path", return_value=Path(directory.name)/"health.json")
        mock.start(); self.addCleanup(mock.stop)
        memory = patch("inference_health._OBSERVATION", None)
        memory.start(); self.addCleanup(memory.stop)

    def args(self):
        return dict(user="admin", team="T", expected_team="T", administrators={"admin"}, model="local")

    @patch("inference_health.requests.post")
    def test_denied(self, post):
        args = self.args(); args["user"] = "member"
        with self.assertRaises(PermissionError):
            probe(**args)
        post.assert_not_called()

    @patch("inference_health.requests.post")
    def test_response(self, post):
        response = post.return_value.__enter__.return_value
        response.status_code = 200
        response.json.return_value = {"message": {"content": "private output"}}
        result = probe(**self.args())
        self.assertIn("response generated", result)
        self.assertNotIn("private output", result)
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        response.status_code = 503
        self.assertEqual(probe(**self.args()), "AI inference: unavailable")

    @patch("inference_health.requests.post")
    def test_cloud_excluded(self, post):
        args = self.args(); args["model"] = "example:cloud"
        self.assertIn("not configured", probe(**args))
        post.assert_not_called()

    @patch("inference_health._OBSERVATION", None)
    def test_observation(self):
        from inference_health import record, latest_observation
        self.assertIn("not tested", latest_observation("local"))
        record("local", "response generated; duration 324ms")
        self.assertIn("324ms", latest_observation("local"))
        self.assertIn("not tested", latest_observation("different"))
        record("local", "unavailable")
        self.assertIn("unavailable", latest_observation("local"))

    def test_restart_and_staleness(self):
        from inference_health import record, latest_observation, observation_path
        with patch("inference_health.time.time", return_value=1000):
            record("local", "response generated; duration 324ms")
        with patch("inference_health._OBSERVATION", None), patch("inference_health.time.time", return_value=1400):
            self.assertIn("historical", latest_observation("local"))
            self.assertIn("324ms", latest_observation("local"))
            self.assertNotIn("local", observation_path().read_text())
            observation_path().write_text("invalid")
            self.assertIn("not tested", latest_observation("local"))


def setUpModule():
    global _admission_fixture
    _admission_fixture = admission_patch("inference_admission.psutil.virtual_memory", return_value=AdmissionMock(percent=50, available=2*1024**3))
    _admission_fixture.start()
    unittest.addModuleCleanup(_admission_fixture.stop)
    cpu = admission_patch("inference_admission.psutil.cpu_percent", return_value=20)
    cpu.start()
    unittest.addModuleCleanup(cpu.stop)
