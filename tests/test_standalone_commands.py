import unittest
import subprocess
import sys
from pathlib import Path
from dataclasses import FrozenInstanceError
from standalone_commands import dispatch_local

class StandaloneCommandsTests(unittest.TestCase):
    def test_closed_catalog(self):
        self.assertEqual(dispatch_local(" HELP ").status,"ok")
        self.assertIn("help",dispatch_local("").text)
        result=dispatch_local("capabilities")
        self.assertIn("not enabled",result.text)
        self.assertIn("untested",result.text)
        self.assertEqual(result.tone,"operational")
        with self.assertRaises(FrozenInstanceError):
            result.status="changed"

    def test_fail_closed(self):
        for value in ("status","teach DNS | content","providers benchmark","help extra","capabilities now","retry abc123def456"):
            self.assertEqual(dispatch_local(value).status,"unavailable")
        for value in (None,1,"help\n","x"*257,"\x00"):
            self.assertEqual(dispatch_local(value).status,"invalid")

    def test_no_slack_or_network_dependency(self):
        script="""
import sys, os, importlib.abc
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in ('slack_bolt','slack_sdk','requests','httpx'):
            raise ImportError('External adapter disabled')
sys.meta_path.insert(0,Block())
os.environ.clear()
from standalone_commands import dispatch_local
assert dispatch_local('help').status=='ok'
assert dispatch_local('capabilities').status=='ok'
assert dispatch_local('status').status=='unavailable'
"""
        subprocess.run([sys.executable,"-c",script],cwd=Path(__file__).resolve().parents[1],check=True,timeout=20)
