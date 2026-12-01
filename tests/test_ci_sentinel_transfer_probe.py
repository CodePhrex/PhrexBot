import hashlib
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock
from ci_sentinel_transfer_probe import fixture_archive, probe_transfer, CONSUMER
from ci_sentinel_artifact import inspect_archive

class TransferProbeTests(unittest.TestCase):
    def setUp(self):
        self.wsl=str(Path.cwd()/"wsl.exe")
        self.payload=fixture_archive()
        self.digest=hashlib.sha256(self.payload).hexdigest().encode()+b"\n"

    def test_canonical_fixture(self):
        self.assertEqual(inspect_archive(self.payload)["file_count"],1)
        self.assertEqual(self.payload,fixture_archive())

    def test_exact_transfer_contract(self):
        run=Mock(return_value=Mock(returncode=0,stdout=self.digest))
        self.assertTrue(probe_transfer(self.wsl,run))
        args=run.call_args.args[0]
        self.assertEqual(args[-3:],["python","-c",CONSUMER])
        self.assertIn("--network=none",args)
        self.assertIn("--read-only",args)
        self.assertNotIn("--volume",args)
        self.assertEqual(run.call_args.kwargs["input"],self.payload)

    def test_digest_mismatch(self):
        self.assertFalse(probe_transfer(self.wsl,Mock(return_value=Mock(returncode=0,stdout=b"wrong"))))

    def test_nonzero(self):
        self.assertFalse(probe_transfer(self.wsl,Mock(return_value=Mock(returncode=1,stdout=self.digest))))

    def test_timeout(self):
        self.assertFalse(probe_transfer(self.wsl,Mock(side_effect=subprocess.TimeoutExpired("fixture",45))))

    def test_runtime_missing(self):
        self.assertFalse(probe_transfer(self.wsl,Mock(side_effect=OSError)))
