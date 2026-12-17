import hashlib
import json
import unittest
import zipfile

from release_final_candidate import stage, package, PYTHON_VERSION
from test_release_integrated_candidate import IntegratedCandidateTests


class FinalCandidateTests(IntegratedCandidateTests):
    def setUp(self):
        super().setUp()
        path = self.runtime / "wheel-manifest.json"
        m = json.loads(path.read_bytes())
        m["python"] = PYTHON_VERSION
        path.write_text(json.dumps(m), encoding="utf-8")

    def test_stage_and_package(self):
        self.assemble()
        target = self.out.parent / "stage"
        stage(self.out, target, self.manifest["commit"], pin=self.pin)
        self.assertTrue((target / "extracted/app/requirements.txt").is_file())
        for asset in ("sentinel.html", "sentinel.js", "sentinel.css"):
            self.assertTrue((target / "extracted/app/sentinel_ui" / asset).is_file())
        installer = self.out.parent / "python.exe"
        installer.write_bytes(b"fixture only")
        digest = hashlib.sha256(installer.read_bytes()).hexdigest()
        report = self.out.parent / "acceptance.json"
        report.write_text(json.dumps({
            "commit": self.manifest["commit"], "python": PYTHON_VERSION,
            "offline_dependencies": "passed", "offline_cli": "passed",
            "offline_dashboard": "passed",
            "source_archive_sha256": hashlib.sha256(self.out.read_bytes()).hexdigest(),
            "live_service": "not_tested", "live_providers": "not_tested",
            "sentinel_worker": "not_activated",
        }), encoding="utf-8")
        final = self.out.parent / "final.zip"
        with self.assertRaises(ValueError):
            package(self.out, installer, report, final, self.manifest["commit"])
        m = package(self.out, installer, report, final, self.manifest["commit"], installer_sha=digest)
        self.assertFalse(m["production_ready"])
        self.assertTrue(m["interpreter_installer_included"])
        self.assertFalse(m["installation_authorized"])

    def test_unsafe_inventory(self):
        self.assemble()
        with zipfile.ZipFile(self.out, "a") as z:
            z.writestr("../escape", b"no")
        target = self.out.parent / "stage"
        with self.assertRaises(ValueError):
            stage(self.out, target, self.manifest["commit"], pin=self.pin)
        self.assertFalse(target.exists())

    def test_wrong_pin(self):
        self.assemble()
        with self.assertRaises(ValueError):
            stage(self.out, self.out.parent / "stage", self.manifest["commit"], pin={})

    def test_wrong_python(self):
        self.assemble()
        with self.assertRaises(ValueError):
            stage(self.out, self.out.parent / "stage", self.manifest["commit"], pin=self.pin, python_version="3.13.1")
