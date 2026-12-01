import hashlib
import io
import tarfile
import unittest
from dataclasses import replace
from ci_sentinel_artifact_binding import bind_pair, verify_pair

def archive(data):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as t:
        e=tarfile.TarInfo("main.py")
        e.size=len(data)
        t.addfile(e,io.BytesIO(data))
    return out.getvalue()

class BindingTests(unittest.TestCase):
    def bind(self, **overrides):
        args=dict(repository="CodePhrex/PhrexBot",head_sha="a"*40,
                  expected_patch_sha256=hashlib.sha256(b"patch").hexdigest(),
                  patch=b"patch",baseline=archive(b"old"),candidate=archive(b"new"))
        args.update(overrides)
        return bind_pair(**args)

    def test_valid_pair(self):
        self.assertTrue(verify_pair(self.bind()))

    def test_patch_mismatch(self):
        self.assertIsNone(self.bind(patch=b"changed"))

    def test_scope_and_head(self):
        self.assertIsNone(self.bind(repository="Other/Repo"))
        self.assertIsNone(self.bind(head_sha="main"))

    def test_identical_artifacts(self):
        self.assertIsNone(self.bind(candidate=archive(b"old")))

    def test_invalid_artifact(self):
        self.assertIsNone(self.bind(candidate=b"bad"))

    def test_tampered_bytes(self):
        self.assertFalse(verify_pair(replace(self.bind(),candidate=archive(b"tampered"))))

    def test_tampered_digest(self):
        self.assertFalse(verify_pair(replace(self.bind(),baseline_sha256="0"*64)))

    def test_invalid_pair(self):
        self.assertFalse(verify_pair(None))
