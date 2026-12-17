import unittest
from unittest.mock import patch
from standalone_session import local_session
from standalone_cli import connected,main
from io import StringIO

class StandaloneSessionTests(unittest.TestCase):
    def test_ephemeral_gateway(self):
        with local_session() as session:
            self.assertNotIn(session.secret,repr(session))
            self.assertEqual(connected("help",session.port,session.secret).status,"ok")
            self.assertEqual(connected("status",session.port,session.secret).status,"denied")
        self.assertEqual(connected("help",session.port,session.secret).status,"unavailable")

    def test_cleanup_on_exception(self):
        with self.assertRaises(RuntimeError):
            with local_session() as session:
                raise RuntimeError("test")
        self.assertEqual(connected("help",session.port,session.secret).status,"unavailable")

    def test_cli_session(self):
        with patch("sys.stdout",new_callable=StringIO) as output:
            self.assertEqual(main(["--session","--json","help"]),0)
            self.assertIn('"status": "ok"',output.getvalue())
            self.assertIn("Mode: offline",output.getvalue())

    def test_exclusive_modes(self):
        with patch("sys.stderr",new_callable=StringIO):
            with self.assertRaises(SystemExit):
                main(["--session","--port","1234","help"])
