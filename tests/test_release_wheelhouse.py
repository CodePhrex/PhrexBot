import hashlib
from pathlib import Path
import tempfile
import subprocess
import unittest
import zipfile

from release_wheelhouse import create_lock, materialize_requirements


class WheelhouseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.wheels = self.root / "wheels"
        self.wheels.mkdir()
        self.requirements = self.root / "requirements.txt"
        self.requirements.write_bytes(b"demo>=1\n")
        self.commit = "a"*40

    def wheel(self, filename, name, version):
        path = self.wheels / filename
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(f"{name}-{version}.dist-info/METADATA",
                       f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
        return path

    def lock(self):
        return create_lock(self.wheels, self.requirements, self.root, self.commit)

    def test_lock_hash_and_normalization(self):
        p = self.wheel("demo_pkg-1.2-py3-none-any.whl", "Demo-Pkg", "1.2")
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        report = self.lock()
        self.assertEqual((self.root/"requirements.lock").read_bytes(),
                         f"demo-pkg==1.2 --hash=sha256:{digest}\n".encode())
        self.assertEqual(report["wheels"][0]["sha256"], digest)
        self.assertFalse(report["installation_authorized"])
        self.assertFalse(report["production_ready"])

    def test_no_overwrite(self):
        self.wheel("demo-1.2-py3-none-any.whl", "demo", "1.2")
        self.lock()
        old = (self.root/"requirements.lock").read_bytes()
        with self.assertRaises(FileExistsError):
            self.lock()
        self.assertEqual((self.root/"requirements.lock").read_bytes(), old)

    def test_duplicate_distribution_rejected(self):
        self.wheel("demo-1.2-py3-none-any.whl", "demo", "1.2")
        self.wheel("demo-1.3-py3-none-any.whl", "demo", "1.3")
        with self.assertRaises(ValueError):
            self.lock()

    def test_filename_metadata_mismatch_rejected(self):
        self.wheel("demo-1.3-py3-none-any.whl", "demo", "1.2")
        with self.assertRaises(ValueError):
            self.lock()

    def test_empty_and_nonwheel_rejected(self):
        with self.assertRaises(ValueError):
            self.lock()
        (self.wheels/"unexpected.txt").write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            self.lock()

    def test_requirements_materialized_from_commit_not_crlf_checkout(self):
        repo = self.root / "repo"
        repo.mkdir()
        def git(*args):
            return subprocess.check_output(["git", "-C", str(repo), *args])
        git("init", "-q")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "user.name", "Fixture")
        git("config", "core.autocrlf", "false")
        req = repo / "requirements.txt"
        req.write_bytes(b"demo==1.2\n")
        git("add", "requirements.txt")
        git("commit", "-qm", "requirements fixture")
        sha = git("rev-parse", "HEAD").decode().strip()
        req.write_bytes(b"demo==1.2\r\n")
        exact = repo / ".phrex-runtime-requirements.txt"
        materialize_requirements(exact, sha, root=repo)
        self.assertEqual(exact.read_bytes(), b"demo==1.2\n")
        self.assertEqual(req.read_bytes(), b"demo==1.2\r\n")
        with self.assertRaises(FileExistsError):
            materialize_requirements(exact, sha, root=repo)
        with self.assertRaises(ValueError):
            materialize_requirements(repo/"other.txt", "0"*40, root=repo)
