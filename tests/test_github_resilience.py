import unittest
from unittest.mock import patch, Mock
import requests
from github_resilience import fetch

class ResilienceTests(unittest.TestCase):
    def response(self, code, headers=None):
        r = Mock(status_code=code, headers=headers or {})
        r.json.return_value = []
        if code >= 400:
            r.raise_for_status.side_effect = requests.HTTPError(str(code))
        return r

    @patch("github_resilience.time.sleep")
    @patch("github_resilience.requests.get")
    def test_retry(self, get, sleep):
        for first in (requests.Timeout(), self.response(503)):
            get.reset_mock(); sleep.reset_mock()
            get.side_effect = [first, self.response(200)]
            self.assertEqual(fetch("a/b", "pulls", "secret"), [])
            self.assertEqual(get.call_count, 2)
            sleep.assert_called_once_with(0.5)
            self.assertEqual(get.call_args.kwargs["timeout"], 15)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])

    @patch("github_resilience.time.sleep")
    @patch("github_resilience.requests.get")
    def test_no_retry(self, get, sleep):
        for code, headers in [(401, {}), (403, {}), (404, {}), (429, {}), (503, {"Retry-After": "60"})]:
            get.reset_mock(); get.return_value = self.response(code, headers)
            with self.assertRaises(requests.HTTPError):
                fetch("a/b", "pulls", "secret")
            get.assert_called_once()
        sleep.assert_not_called()
