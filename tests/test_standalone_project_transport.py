import unittest
from unittest.mock import patch,MagicMock
from standalone_project_transport import make_fetch,MAX_BYTES
import requests

class StandaloneProjectTransportTests(unittest.TestCase):
    def setUp(self):
        self.fetch=make_fetch({"phrex":"CodePhrex/PhrexBot"})
        self.token="github_pat_"+"a"*40

    def test_exact_get(self):
        with patch("standalone_project_transport.requests.Session") as factory:
            session=factory.return_value.__enter__.return_value
            response=session.get.return_value.__enter__.return_value
            response.status_code=200
            response.iter_content.return_value=[b"[]"]
            self.assertEqual(self.fetch("CodePhrex/PhrexBot","pulls?state=open&per_page=1",self.token),[])
            self.assertFalse(session.trust_env)
            args,kwargs=session.get.call_args
            self.assertEqual(args[0],"https://api.github.com/repos/CodePhrex/PhrexBot/pulls?state=open&per_page=1")
            self.assertFalse(kwargs["allow_redirects"])
            self.assertTrue(kwargs["stream"])

    def test_rejected_operations_never_open_session(self):
        with patch("standalone_project_transport.requests.Session") as factory:
            for repo,endpoint in (("Other/Repo","commits?per_page=1"),("CodePhrex/PhrexBot","issues"),("CodePhrex/PhrexBot","../user")):
                with self.assertRaises(ValueError):
                    self.fetch(repo,endpoint,self.token)
            with self.assertRaises(ValueError):
                self.fetch("CodePhrex/PhrexBot","commits?per_page=1","bad\nsecret")
            factory.assert_not_called()

    def test_response_constraints(self):
        with patch("standalone_project_transport.requests.Session") as factory:
            response=factory.return_value.__enter__.return_value.get.return_value.__enter__.return_value
            response.status_code=302
            with self.assertRaises(requests.HTTPError):
                self.fetch("CodePhrex/PhrexBot","commits?per_page=1",self.token)
            response.status_code=200
            for data in (b"{}",b"x"*(MAX_BYTES+1)):
                response.iter_content.return_value=[data]
                with self.assertRaises(ValueError):
                    self.fetch("CodePhrex/PhrexBot","commits?per_page=1",self.token)

    def test_inventory_snapshot(self):
        repos={"phrex":"CodePhrex/PhrexBot"}
        fetch=make_fetch(repos)
        repos["phrex"]="Other/Repo"
        with self.assertRaises(ValueError):
            fetch("Other/Repo","commits?per_page=1",self.token)
