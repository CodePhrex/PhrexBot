import hashlib
import subprocess
import sys
import unittest
from dataclasses import replace
from ci_sentinel_phrexbot_harness import (ACCEPTANCE_PROFILE,HARNESS,
    FIXTURE_BASELINE,FIXTURE_CANDIDATE,fixture_harness)
from ci_sentinel_regression_profile import PRODUCTION_PROFILES

class HarnessTests(unittest.TestCase):
    def run_fixture(self,source):
        return subprocess.run([sys.executable,"-I","-c",HARNESS.decode()],
                              input=source,capture_output=True,timeout=5).returncode

    def test_baseline(self):
        self.assertEqual(self.run_fixture(FIXTURE_BASELINE),1)

    def test_candidate(self):
        self.assertEqual(self.run_fixture(FIXTURE_CANDIDATE),0)

    def test_malformed(self):
        for source in (b"(",b"x=1",b"PRODUCTION_ENABLED=1",
                       b"PRODUCTION_ENABLED=False\nPRODUCTION_ENABLED=True"):
            self.assertEqual(self.run_fixture(source),2)

    def test_oversize(self):
        self.assertEqual(self.run_fixture(b"x"*65537),2)

    def test_digest(self):
        self.assertEqual(hashlib.sha256(fixture_harness(ACCEPTANCE_PROFILE)).hexdigest(),
                         ACCEPTANCE_PROFILE.harness_digest)

    def test_wrong_profile(self):
        self.assertIsNone(fixture_harness(replace(ACCEPTANCE_PROFILE,harness_digest="0"*64)))

    def test_no_production_activation(self):
        self.assertEqual(PRODUCTION_PROFILES,{})
