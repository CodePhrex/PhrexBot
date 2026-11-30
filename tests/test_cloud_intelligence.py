import unittest
from unittest.mock import MagicMock
from neural_engine import CloudIntelligence

class CloudTests(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.args = dict(user_id="U", team_id="T", expected_team="T", administrators={"U"}, public_approved=True)
    def test_denials(self):
        for enabled, changes in ((False, {}), (True, {"public_approved":False}), (True,{"team_id":"other"}), (True,{"user_id":"*"})):
            with self.assertRaises(PermissionError):
                CloudIntelligence("example:cloud", enabled, self.session).answer("hello", **dict(self.args, **changes))
        self.session.post.assert_not_called()
    def test_success(self):
        response = self.session.post.return_value.__enter__.return_value
        response.status_code = 200
        response.json.return_value = {"message":{"content":"hello"}}
        self.assertEqual(CloudIntelligence("example:cloud", True, self.session).answer("hello", **self.args), "hello")
        self.assertFalse(self.session.post.call_args.kwargs["allow_redirects"])
    def test_payment(self):
        self.session.post.return_value.__enter__.return_value.status_code = 402
        with self.assertRaises(RuntimeError):
            CloudIntelligence("example:cloud", True, self.session).answer("hello", **self.args)
