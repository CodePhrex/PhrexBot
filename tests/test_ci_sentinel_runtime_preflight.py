import json
import subprocess
import unittest
from unittest.mock import patch
from ci_sentinel_runtime_preflight import CHECKS, PROBE, preflight

class RuntimePreflightTests(unittest.TestCase):
    def run_probe(self, payload, code=0):
        with patch("ci_sentinel_runtime_preflight.fixture_command", return_value=["trusted"]) as command:
            def run(args, **kwargs):
                self.assertEqual(args, ["trusted"])
                self.assertEqual(kwargs["input"], PROBE.encode())
                self.assertEqual(kwargs["timeout"], 45)
                return subprocess.CompletedProcess(args, code, payload)
            result = preflight("wsl", run=run)
            command.assert_called_once_with("wsl")
            self.assertFalse(result["production_enabled"])
            return result

    def test_all_checks(self):
        self.assertTrue(self.run_probe(json.dumps(dict.fromkeys(CHECKS, True)).encode())["passed"])

    def test_each_check_fails_closed(self):
        for key in CHECKS:
            checks = dict.fromkeys(CHECKS, True)
            checks[key] = False
            with self.subTest(key=key):
                self.assertFalse(self.run_probe(json.dumps(checks).encode())["passed"])

    def test_bad_response(self):
        for payload in (b"bad", b"[]", b"{}", b"x"*4097,
                        json.dumps(dict.fromkeys(CHECKS, 1)).encode(),
                        json.dumps({**dict.fromkeys(CHECKS, True), "extra": True}).encode()):
            with self.subTest(payload=payload[:30]):
                self.assertFalse(self.run_probe(payload)["passed"])

    def test_nonzero(self):
        self.assertFalse(self.run_probe(json.dumps(dict.fromkeys(CHECKS, True)).encode(), 1)["passed"])

    def test_timeout(self):
        with patch("ci_sentinel_runtime_preflight.fixture_command", return_value=["trusted"]):
            def run(*args, **kwargs):
                raise subprocess.TimeoutExpired("trusted", 45)
            self.assertFalse(preflight("wsl", run=run)["passed"])

if __name__ == "__main__":
    unittest.main()
