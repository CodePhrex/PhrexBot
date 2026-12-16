import json
from pathlib import Path
import tempfile
import unittest

import test_release_source_candidate as sources
import test_release_wheelhouse as wheels
import test_release_wrapper_candidate as wrappers
from release_source_candidate import build_candidate
from release_integrated_candidate import assemble


class IntegratedCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = sources.SourceCandidateTests()
        fixture.setUp()
        cls.addClassCleanup(fixture.doCleanups)
        cls.source = fixture.root / "source.zip"
        cls.manifest = build_candidate(fixture.repo, cls.source)
        cls.requirements = (fixture.repo / "requirements.txt").read_bytes()

    def setUp(self):
        w, v = wheels.WheelhouseTests(), wrappers.WrapperCandidateTests()
        w.setUp()
        v.setUp()
        self.addCleanup(w.doCleanups)
        self.addCleanup(v.doCleanups)
        w.commit = self.manifest["commit"]
        w.requirements.write_bytes(self.requirements)
        w.wheel("demo-1.2-py3-none-any.whl", "demo", "1.2")
        # Simulated Windows manifest for fixture tests; actual platform/installation
        # are verified by the Windows CI runtime job.
        m = w.lock()
        m.update(platform="win32", machine="AMD64", python="3.13.1")
        (w.root/"wheel-manifest.json").write_text(json.dumps(m), encoding="utf-8")
        w.requirements.unlink()
        self.runtime, self.wrapper, self.pin = w.root, v.directory, v.pin
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)/"integrated.zip"

    def assemble(self):
        return assemble(self.source, self.runtime, self.wrapper, self.out,
                        commit=self.manifest["commit"], pin=self.pin)

    def test_integrated_review_only(self):
        m = self.assemble()
        self.assertTrue(self.out.is_file())
        self.assertFalse(m["production_ready"])
        self.assertFalse(m["installation_authorized"])
        self.assertFalse(m["interpreter_included"])
        self.assertFalse(m["service_configuration_included"])

    def test_different_commit_rejected(self):
        path = self.runtime/"wheel-manifest.json"
        m = json.loads(path.read_text(encoding="utf-8"))
        m["commit"] = "0"*40
        path.write_text(json.dumps(m), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.assemble()
        self.assertFalse(self.out.exists())

    def test_lock_tamper_rejected(self):
        (self.runtime/"requirements.lock").write_bytes(b"modified")
        with self.assertRaises(ValueError):
            self.assemble()

    def test_wrapper_tamper_rejected(self):
        (self.wrapper/"WinSW-x64.exe").write_bytes(b"fixture wrappez")
        with self.assertRaises(ValueError):
            self.assemble()

    def test_requirements_digest_mismatch_rejected(self):
        path = self.runtime/"wheel-manifest.json"
        m = json.loads(path.read_text(encoding="utf-8"))
        m["input_requirements_sha256"] = "0"*64
        path.write_text(json.dumps(m), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "requirements digest"):
            self.assemble()
