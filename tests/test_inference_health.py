import unittest
from unittest.mock import patch
from inference_health import probe

class InferenceHealthTests(unittest.TestCase):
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
