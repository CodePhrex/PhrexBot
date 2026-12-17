import unittest
from hashlib import sha256
from source_intake import intake, source_url

class SourceIntakeTests(unittest.TestCase):
    def test_valid_candidate(self):
        url=source_url("nist-csf")
        result=intake("nist-csf",url,"Public framework","Example public text")
        self.assertEqual(result.url,url)
        self.assertEqual(result.digest,sha256(b"Example public text").hexdigest())
        self.assertEqual(result.source_id,"nist-csf")
        self.assertTrue(result.received_at.endswith("+00:00"))

    def test_reject_arbitrary_urls(self):
        for url in ("http://www.nist.gov/cyberframework","https://127.0.0.1/",
                    "https://www.nist.gov.evil.test/cyberframework",
                    "https://www.nist.gov/cyberframework?x=1",
                    "https://www.nist.gov/cyberframework#fragment"):
            with self.assertRaises(ValueError):
                intake("nist-csf",url,"Title","Text")
        with self.assertRaises(ValueError):
            source_url("unknown")

    def test_reject_invalid_content(self):
        url=source_url("sqlite-docs")
        for title,content in (("", "text"),("title",""),("title","x"*16001),
                              ("title","TOKEN=example"),("title","bad\x00text")):
            with self.assertRaises(ValueError):
                intake("sqlite-docs",url,title,content)

    def test_reviewed_linux_endpoints(self):
        expected = {
            "linux-kernel": "https://docs.kernel.org/",
            "linux-man": "https://man7.org/linux/man-pages/index.html",
            "linux-bash": "https://www.gnu.org/software/bash/manual/html_node/What-is-Bash_003f.html",
        }
        for source, url in expected.items():
            self.assertEqual(source_url(source), url)
            self.assertEqual(intake(source,url,"Documentation","Public example").url,url)
            for altered in (url+"?other=1",url+"#section","https://localhost/"):
                with self.assertRaises(ValueError):
                    intake(source,altered,"Documentation","Public example")
        for rejected in ("linux-systemd","linux-ubuntu"):
            with self.assertRaises(ValueError):
                source_url(rejected)
