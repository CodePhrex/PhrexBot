import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from release_source_candidate import build_candidate, verify_candidate, REQUIRED, DOCS, MANIFEST, DASHBOARD_ASSETS


class SourceCandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        for name in sorted(REQUIRED | set(DOCS) | {"extra_module.py", ".env", "state.db", "wrapper.exe", "sentinel_ui/private.txt"}):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("fixture " + name).encode())
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args])

    def test_reproducible_pinned_source_and_exclusions(self):
        one = self.root / "one.zip"
        two = self.root / "two.zip"
        manifest = build_candidate(self.repo, one)
        (self.repo / "bot.py").write_bytes(b"dirty working copy")
        (self.repo / "untracked.py").write_bytes(b"untracked")
        build_candidate(self.repo, two)
        self.assertEqual(one.read_bytes(), two.read_bytes())
        self.assertFalse(manifest["installation_authorized"])
        self.assertFalse(manifest["production_ready"])
        with zipfile.ZipFile(one) as z:
            self.assertEqual(z.read("app/bot.py"), b"fixture bot.py")
            self.assertIn("app/extra_module.py", z.namelist())
            for name in DASHBOARD_ASSETS:
                self.assertEqual(z.read("app/" + name), ("fixture " + name).encode())
            self.assertNotIn("app/sentinel_ui/private.txt", z.namelist())
            for excluded in (".env", "state.db", "wrapper.exe", "untracked.py"):
                self.assertNotIn("app/" + excluded, z.namelist())

    def test_missing_required_module_fails(self):
        self.git("rm", "-q", "service_entry.py")
        self.git("commit", "-qm", "remove required file")
        out = self.root / "incomplete.zip"
        with self.assertRaises(ValueError):
            build_candidate(self.repo, out)
        self.assertFalse(out.exists())

    def test_missing_dashboard_asset_fails(self):
        self.git("rm", "-q", "sentinel_ui/sentinel.js")
        self.git("commit", "-qm", "remove dashboard asset")
        with self.assertRaises(ValueError):
            build_candidate(self.repo, self.root / "incomplete-dashboard.zip")
        self.assertFalse((self.root / "incomplete-dashboard.zip").exists())

    def test_hash_and_commit_check(self):
        out = self.root / "candidate.zip"
        manifest = build_candidate(self.repo, out)
        with self.assertRaises(ValueError):
            verify_candidate(out, expected_commit="0"*40)
        damaged = self.root / "damaged.zip"
        with zipfile.ZipFile(out) as original, zipfile.ZipFile(damaged, "w") as z:
            for path in original.namelist():
                z.writestr(path, b"modified" if path == "app/bot.py" else original.read(path))
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            verify_candidate(damaged, expected_commit=manifest["commit"])

    def test_no_overwrite(self):
        out = self.root / "existing.zip"
        out.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            build_candidate(self.repo, out)
        self.assertEqual(out.read_bytes(), b"existing")

    def test_extra_archive_entry_rejected(self):
        out = self.root / "candidate.zip"
        manifest = build_candidate(self.repo, out)
        with zipfile.ZipFile(out, "a") as z:
            z.writestr("unexpected", b"fixture")
        with self.assertRaises(ValueError):
            verify_candidate(out, expected_commit=manifest["commit"])
