import io
import tarfile
import unittest
from ci_sentinel_artifact import inspect_archive, MAX_FILE_BYTES

def archive(entries):
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode="w",format=tarfile.USTAR_FORMAT) as t:
        for name,data,kind in entries:
            e=tarfile.TarInfo(name)
            e.type=kind
            e.size=len(data)
            t.addfile(e,io.BytesIO(data))
    return buf.getvalue()

class ArtifactTests(unittest.TestCase):
    def test_regular_files(self):
        result=inspect_archive(archive([("src/main.py",b"x",tarfile.REGTYPE)]))
        self.assertEqual(result["file_count"],1)
        self.assertEqual(result["total_bytes"],1)
        self.assertEqual(len(result["archive_sha256"]),64)

    def test_unsafe_paths(self):
        for name in ("../x","/x","a/../x","a\\x","NUL.txt",".git/config","a:stream","a."):
            with self.subTest(name=name):
                self.assertIsNone(inspect_archive(archive([(name,b"x",tarfile.REGTYPE)])))

    def test_nonregular(self):
        for kind in (tarfile.SYMTYPE,tarfile.LNKTYPE,tarfile.DIRTYPE,tarfile.FIFOTYPE):
            self.assertIsNone(inspect_archive(archive([("x",b"",kind)])))

    def test_case_collision(self):
        self.assertIsNone(inspect_archive(archive([("a.py",b"x",tarfile.REGTYPE),("A.py",b"y",tarfile.REGTYPE)])))

    def test_parent_collision(self):
        self.assertIsNone(inspect_archive(archive([("a",b"x",tarfile.REGTYPE),("a/b",b"y",tarfile.REGTYPE)])))

    def test_oversized_file(self):
        self.assertIsNone(inspect_archive(archive([("x",b"x"*(MAX_FILE_BYTES+1),tarfile.REGTYPE)])))

    def test_invalid_payload(self):
        for payload in (b"",b"not a tar",None,archive([])):
            self.assertIsNone(inspect_archive(payload))
