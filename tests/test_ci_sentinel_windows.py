import os
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock
from ci_sentinel_windows import settings, protected_setting

class LauncherTests(unittest.TestCase):
    def test_role_scoped_credentials(self):
        data=Path("fixture")
        read=Mock(return_value="fixture-only")
        self.assertEqual(settings("listener",data,read),{"PHREX_CI_DB":str(data/"incidents.sqlite3"),"PHREX_CI_WEBHOOK_SECRET":"fixture-only","PHREX_CI_PORT":"8787"})
        read.assert_called_once_with(data,"webhook.dpapi")
        read.reset_mock()
        self.assertEqual(settings("slack",data,read)["SLACK_BOT_TOKEN"],"fixture-only")
        read.assert_called_once_with(data,"slack.dpapi")
        read.reset_mock()
        self.assertNotIn("SLACK_BOT_TOKEN",settings("dashboard",data,read))
        read.assert_not_called()
    def test_invalid_role(self):
        read=Mock()
        with self.assertRaises(ValueError):
            settings("repair",Path("fixture"),read)
        read.assert_not_called()
    def test_missing_secret_fails_closed(self):
        read=Mock(side_effect=OSError("unavailable"))
        with self.assertRaises(OSError):
            settings("listener",Path("fixture"),read)
    def test_invalid_encrypted_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            (path/"webhook.dpapi").write_text("not hex",encoding="ascii")
            with self.assertRaises(ValueError):
                protected_setting(path,"webhook.dpapi")

if __name__=="__main__":
    unittest.main()
