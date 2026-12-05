import unittest
from unittest.mock import patch,Mock
from standalone_session import local_session,project_inventory
from standalone_cli import connected,main
from io import StringIO

class ConnectedProjectSessionTests(unittest.TestCase):
    TOKEN="github_pat_"+"a"*40
    def test_selected_project_only(self):
        fetch=Mock(return_value=[])
        with patch("standalone_session.make_fetch",return_value=fetch) as factory:
            with local_session(projects=["phrexbot"],github_token=self.TOKEN) as s:
                self.assertEqual(connected("status phrexbot",s.port,s.secret).status,"ok")
                self.assertEqual(connected("status astralis",s.port,s.secret).status,"unavailable")
                self.assertEqual(connected("teach x",s.port,s.secret).status,"unavailable")
            factory.assert_called_once_with({"phrexbot":"CodePhrex/PhrexBot"})
            fetch.assert_called_once_with("CodePhrex/PhrexBot","pulls?state=open&per_page=1",self.TOKEN)

    def test_invalid_scope_and_token(self):
        for names in ([],["other"],["phrexbot","phrexbot"]):
            with self.assertRaises(ValueError):
                project_inventory(names)
        for names,token in ((["phrexbot"],None),(["phrexbot"],"classic"),([],self.TOKEN)):
            with self.assertRaises(ValueError):
                with local_session(projects=names,github_token=token):
                    self.fail("Unexpected session")

    def test_explicit_interactive_token_only(self):
        with patch("sys.stdin.isatty",return_value=True),patch("standalone_cli.getpass.getpass",return_value=self.TOKEN),patch("standalone_session.make_fetch",return_value=Mock(return_value=[])),patch("sys.stdout",new_callable=StringIO) as output:
            self.assertEqual(main(["--project-session","--project","phrexbot","--json","status"]),0)
            self.assertNotIn(self.TOKEN,output.getvalue())
            self.assertIn("No open pull requests",output.getvalue())
