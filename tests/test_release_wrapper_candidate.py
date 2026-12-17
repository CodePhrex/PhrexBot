import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from release_wrapper_candidate import PIN, verify_staged


class WrapperCandidateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.pin = json.loads(PIN.read_text(encoding="utf-8"))
        for meta, data in ((self.pin["candidate"], b"fixture wrapper"),
                           (self.pin["candidate"]["license"], b"fixture license")):
            (self.directory / meta["filename"]).write_bytes(data)
            meta.update(size=len(data), sha256=hashlib.sha256(data).hexdigest())

    def test_verified_review_only_manifest(self):
        m = verify_staged(self.directory, self.pin)
        self.assertEqual(len(m["files"]), 2)
        self.assertFalse(m["production_ready"])
        self.assertFalse(m["installation_authorized"])

    def test_tampered_wrapper_rejected(self):
        (self.directory/"WinSW-x64.exe").write_bytes(b"fixture wrappez")
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify_staged(self.directory, self.pin)

    def test_missing_license_rejected(self):
        (self.directory/"LICENSE.txt").unlink()
        with self.assertRaises(ValueError):
            verify_staged(self.directory, self.pin)

    def test_extra_file_rejected(self):
        (self.directory/"unexpected").write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            verify_staged(self.directory, self.pin)

    def test_pin_does_not_authorize_installation(self):
        self.pin["installation_authorized"] = True
        with self.assertRaises(ValueError):
            verify_staged(self.directory, self.pin)
