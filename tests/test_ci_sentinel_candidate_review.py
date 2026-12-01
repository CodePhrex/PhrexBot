import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from ci_sentinel_candidate_review import inspect_candidate, bounded_read

class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        sha="a"*40
        key="CodePhrex/PhrexBot:123:1:"+sha
        ident=hashlib.sha256(key.encode()).hexdigest()[:24]
        self.item=dict(repository="CodePhrex/PhrexBot",run_id=123,attempt=1,
                       head_sha=sha,state="dispatched",receipt="sentinel/repair-"+ident)
        (self.root/ident).mkdir()
        self.git=str(self.root/"git.exe")
        self.patch=b"fixture patch"
        self.names=b"calculator.py\0"
        self.head=sha.encode()
        def read(args,**kwargs):
            cmd=args[3:]
            value=(self.head if cmd[0]=="rev-parse" else
                   self.item["receipt"].encode() if cmd[0]=="symbolic-ref" else
                   self.names if "--name-only" in cmd and "--cached" not in cmd else
                   self.patch if "--binary" in cmd else b"")
            return value
        self.run=Mock(side_effect=read)

    def inspect(self):
        return inspect_candidate(self.item,self.root,self.git,self.run)

    def test_fingerprint_not_success(self):
        result=self.inspect()
        self.assertEqual(result["state"],"review_required")
        self.assertEqual(result["patch_sha256"],hashlib.sha256(self.patch).hexdigest())

    def test_wrong_head(self):
        self.head=b"b"*40
        self.assertIsNone(self.inspect())

    def test_protected_paths(self):
        for path in (b".github/workflows/ci.yml\0",b"Tests/test_x.py\0",b".gitattributes\0"):
            self.names=path
            self.assertIsNone(self.inspect())

    def test_wrong_receipt(self):
        self.item["receipt"]="wrong"
        self.assertIsNone(self.inspect())
        self.run.assert_not_called()

    def test_empty_or_oversized(self):
        for patch in (b"",b"x"*(1024*1024+1)):
            self.patch=patch
            self.assertIsNone(self.inspect())

    def test_not_dispatched(self):
        self.item["state"]="uncertain"
        self.assertIsNone(self.inspect())
        self.run.assert_not_called()

class BoundedReadTests(unittest.TestCase):
    def test_small_output(self):
        self.assertEqual(bounded_read([sys.executable,"-c","print('ok')"],cwd=".",limit=32).strip(),b"ok")

    def test_oversized_output(self):
        with self.assertRaises(ValueError):
            bounded_read([sys.executable,"-c","import sys; sys.stdout.write('x'*100000)"],cwd=".",limit=64)

    def test_timeout(self):
        with self.assertRaises(ValueError):
            bounded_read([sys.executable,"-c","import time; time.sleep(10)"],cwd=".",timeout=0.2)
