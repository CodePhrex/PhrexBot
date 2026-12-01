import io
import tarfile
import unittest
from ci_sentinel_canonical_artifact import canonicalize

def make(names, uid=123, mtime=99, mode=0o4755):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w",format=tarfile.USTAR_FORMAT) as t:
        for name in names:
            e=tarfile.TarInfo(name)
            e.size=1
            e.uid=uid
            e.gid=uid
            e.uname="owner"
            e.gname="group"
            e.mtime=mtime
            e.mode=mode
            t.addfile(e,io.BytesIO(b"x"))
    return out.getvalue()

class CanonicalTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(canonicalize(make(["b","a"])),canonicalize(make(["a","b"],uid=8,mtime=1)))

    def test_metadata_stripped(self):
        result=canonicalize(make(["src/x"]))
        with tarfile.open(fileobj=io.BytesIO(result),mode="r:") as t:
            e=t.next()
            self.assertEqual((e.uid,e.gid,e.uname,e.gname,e.mtime,e.mode),(0,0,"","",0,0o755))
            self.assertEqual(t.extractfile(e).read(),b"x")

    def test_nonexecutable(self):
        result=canonicalize(make(["x"],mode=0o666))
        with tarfile.open(fileobj=io.BytesIO(result),mode="r:") as t:
            self.assertEqual(t.next().mode,0o644)

    def test_idempotent(self):
        result=canonicalize(make(["x"]))
        self.assertEqual(canonicalize(result),result)

    def test_trailing_data_removed(self):
        raw=make(["x"])
        self.assertEqual(canonicalize(raw+b"extra"),canonicalize(raw))

    def test_unsafe_rejected(self):
        self.assertIsNone(canonicalize(make(["../x"])))
        self.assertIsNone(canonicalize(b"invalid"))
