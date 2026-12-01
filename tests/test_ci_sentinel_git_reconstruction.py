import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from ci_sentinel_git_reconstruction import GitReconstruction
from ci_sentinel_source_reconstruction import reconstruct

@unittest.skipUnless(shutil.which("git"),"Git unavailable")
class GitReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.work=self.root/"work"
        self.work.mkdir()
        self.git=str(Path(shutil.which("git")).resolve())
        self.repo="CodePhrex/PhrexBot"
        self.run_git("init")
        self.run_git("config","user.name","Fixture")
        self.run_git("config","user.email","fixture@example.invalid")
        self.run_git("config","core.autocrlf","false")
        (self.work/"main.py").write_bytes(b"def add(a,b): return a-b\n")
        self.run_git("add","main.py")
        self.run_git("commit","-m","baseline")
        self.sha=self.run_git("rev-parse","HEAD").decode().strip()
        self.bare=self.root/"trusted.git"
        self.run_git("clone","--bare",str(self.work),str(self.bare))
        (self.work/"main.py").write_bytes(b"def add(a,b): return a+b\n")
        self.patch=self.run_git("diff","--binary","--no-ext-diff","--no-textconv","HEAD","--")
        self.digest=hashlib.sha256(self.patch).hexdigest()
        self.backend=GitReconstruction(self.git,{self.repo:self.bare})

    def run_git(self,*args):
        return subprocess.run([self.git,*args],cwd=self.work,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,check=True,timeout=20).stdout

    def file(self,archive):
        with tarfile.open(fileobj=io.BytesIO(archive),mode="r:") as t:
            return t.extractfile("main.py").read()

    def test_actual_reconstruction(self):
        pair=reconstruct(self.repo,self.sha,self.digest,self.patch,self.backend)
        self.assertIsNotNone(pair)
        self.assertEqual(self.file(pair.baseline),b"def add(a,b): return a-b\n")
        self.assertEqual(self.file(pair.candidate),b"def add(a,b): return a+b\n")
        self.assertFalse((self.bare/"index").exists())
        self.assertEqual(self.run_git("--git-dir="+str(self.bare),"rev-parse","HEAD").decode().strip(),self.sha)

    def test_worktree_not_trusted(self):
        (self.work/"main.py").write_bytes(b"unrelated mutation\n")
        pair=reconstruct(self.repo,self.sha,self.digest,self.patch,self.backend)
        self.assertIsNotNone(pair)
        self.assertEqual(self.file(pair.candidate),b"def add(a,b): return a+b\n")

    def test_wrong_head(self):
        self.assertIsNone(reconstruct(self.repo,"0"*40,self.digest,self.patch,self.backend))

    def test_invalid_patch(self):
        patch=b"not a patch"
        self.assertIsNone(reconstruct(self.repo,self.sha,hashlib.sha256(patch).hexdigest(),patch,self.backend))

    def test_nonbare_repository_rejected(self):
        backend=GitReconstruction(self.git,{self.repo:self.work/".git"})
        self.assertIsNone(reconstruct(self.repo,self.sha,self.digest,self.patch,backend))

    def test_missing_repository(self):
        backend=GitReconstruction(self.git,{})
        self.assertIsNone(reconstruct(self.repo,self.sha,self.digest,self.patch,backend))
