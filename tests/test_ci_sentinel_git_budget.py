import os
import sys
import unittest
from ci_sentinel_git_budget import collect, remaining

class GitBudgetTests(unittest.TestCase):
    def invoke(self,code,limit=128,timeout=5,data=b""):
        return collect([sys.executable,"-c",code],cwd=os.getcwd(),
                       env=os.environ.copy(),data=data,limit=limit,timeout=timeout)

    def test_output(self):
        self.assertEqual(self.invoke("print('ok')").strip(),b"ok")

    def test_input(self):
        self.assertEqual(self.invoke("import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())",data=b"fixture"),b"fixture")

    def test_overflow(self):
        with self.assertRaises(ValueError):
            self.invoke("print('x'*4096)",limit=32)

    def test_timeout(self):
        with self.assertRaises(ValueError):
            self.invoke("import time; time.sleep(10)",timeout=0.2)

    def test_nonzero(self):
        with self.assertRaises(ValueError):
            self.invoke("raise SystemExit(1)")

    def test_deadline(self):
        self.assertEqual(remaining(100,lambda:95),5)
        self.assertEqual(remaining(100,lambda:0),20)
        with self.assertRaises(TimeoutError):
            remaining(100,lambda:100)
