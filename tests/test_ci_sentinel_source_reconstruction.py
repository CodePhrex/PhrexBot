import hashlib
import io
import tarfile
import unittest
from unittest.mock import Mock
from ci_sentinel_source_reconstruction import reconstruct

def snapshot(data):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as t:
        e=tarfile.TarInfo("main.py")
        e.size=len(data)
        t.addfile(e,io.BytesIO(data))
    return out.getvalue()

class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.repo="CodePhrex/PhrexBot"
        self.sha="a"*40
        self.patch=b"patch"
        self.digest=hashlib.sha256(self.patch).hexdigest()
        self.backend=Mock()
        self.backend.read_baseline.return_value=(self.sha,snapshot(b"old"))
        self.backend.apply_patch.return_value=(self.sha,self.digest,snapshot(b"new"))

    def call(self):
        return reconstruct(self.repo,self.sha,self.digest,self.patch,self.backend)

    def test_valid(self):
        pair=self.call()
        self.assertIsNotNone(pair)
        self.assertEqual(pair.head_sha,self.sha)
        self.backend.read_baseline.assert_called_once_with(self.repo,self.sha)
        self.backend.apply_patch.assert_called_once_with(self.repo,self.sha,self.patch)

    def test_wrong_baseline(self):
        self.backend.read_baseline.return_value=("b"*40,snapshot(b"old"))
        self.assertIsNone(self.call())
        self.backend.apply_patch.assert_not_called()

    def test_wrong_candidate_head(self):
        self.backend.apply_patch.return_value=("b"*40,self.digest,snapshot(b"new"))
        self.assertIsNone(self.call())

    def test_wrong_applied_digest(self):
        self.backend.apply_patch.return_value=(self.sha,"0"*64,snapshot(b"new"))
        self.assertIsNone(self.call())

    def test_patch_mismatch(self):
        self.patch=b"changed"
        self.assertIsNone(self.call())
        self.backend.read_baseline.assert_not_called()

    def test_backend_failure(self):
        self.backend.read_baseline.side_effect=OSError
        self.assertIsNone(self.call())

    def test_no_backend(self):
        self.backend=None
        self.assertIsNone(self.call())

    def test_invalid_scope(self):
        self.repo="Other/Repo"
        self.assertIsNone(self.call())
        self.backend.read_baseline.assert_not_called()

    def test_invalid_archive(self):
        self.backend.apply_patch.return_value=(self.sha,self.digest,b"bad")
        self.assertIsNone(self.call())
