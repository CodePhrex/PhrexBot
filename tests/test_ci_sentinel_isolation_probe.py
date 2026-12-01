import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock
from ci_sentinel_isolation_probe import probe, fixture_command, BASELINE, CANDIDATE, IMAGE, FLAGS

class FixtureRunnerTests(unittest.TestCase):
    def setUp(self):
        self.wsl=str(Path.cwd()/"wsl.exe")
        self.run=Mock(side_effect=[Mock(returncode=1),Mock(returncode=0)])

    def test_fixed_isolation_command(self):
        args=fixture_command(self.wsl)
        self.assertEqual(args[-3:],[IMAGE,"python","-"])
        for flag in FLAGS:
            self.assertIn(flag,args)
        self.assertIn("sentinel",args)

    def test_expected_comparison(self):
        self.assertEqual(probe(self.wsl,self.run),dict(fixture_passed=True,baseline_exit=1,candidate_exit=0,production_enabled=False))
        calls=self.run.call_args_list
        self.assertEqual(calls[0].kwargs["input"],BASELINE.encode())
        self.assertEqual(calls[1].kwargs["input"],CANDIDATE.encode())
        self.assertEqual(calls[0].args,calls[1].args)
        self.assertEqual(calls[0].kwargs["timeout"],45)

    def test_unexpected_baseline_success(self):
        self.run.side_effect=[Mock(returncode=0),Mock(returncode=0)]
        self.assertFalse(probe(self.wsl,self.run)["fixture_passed"])

    def test_container_start_failure(self):
        self.run.side_effect=[Mock(returncode=125),Mock(returncode=0)]
        self.assertFalse(probe(self.wsl,self.run)["fixture_passed"])

    def test_timeout(self):
        self.run.side_effect=subprocess.TimeoutExpired("fixture",45)
        self.assertEqual(probe(self.wsl,self.run),dict(fixture_passed=False,production_enabled=False))

    def test_relative_executable_rejected(self):
        with self.assertRaises(ValueError):
            fixture_command("wsl.exe")
