import unittest
from unittest.mock import Mock
from standalone_dispatch import Dispatcher
from standalone_identity import Authorization,Principal,Realm,Capability,Grant

class StandaloneDispatchTests(unittest.TestCase):
    def setUp(self):
        self.p=Principal(Realm.LOCAL,"machine","user")
        self.other=Principal(Realm.SLACK,"machine","user")
        self.auth=Authorization([Grant(self.p,Capability.CATALOG),Grant(self.p,Capability.PROJECT)])
        self.fetch=Mock(return_value=[])
        self.repos={"alpha":"CodePhrex/Alpha","beta":"CodePhrex/Beta"}

    def connected(self,auth=None):
        return Dispatcher(self.auth if auth is None else auth,connected=True,repos=self.repos,token="test",fetch=self.fetch)

    def test_connected_exact_repository(self):
        d=self.connected()
        r=d.execute(self.p,"STATUS ALPHA")
        self.assertEqual(r.status,"ok")
        self.assertIn("alpha: No open pull requests",r.text)
        self.assertNotIn("beta:",r.text)
        self.fetch.assert_called_once_with("CodePhrex/Alpha","pulls?state=open&per_page=1","test")

    def test_default_deny_and_cross_realm_no_io(self):
        d=self.connected()
        for p in (self.other,None):
            self.assertEqual(d.execute(p,"status").status,"denied")
        d=self.connected(Authorization())
        self.assertEqual(d.execute(self.p,"status").status,"denied")
        self.fetch.assert_not_called()

    def test_offline_no_io_and_catalog(self):
        d=Dispatcher(self.auth,fetch=self.fetch)
        self.assertEqual(d.execute(self.p,"status").status,"unavailable")
        r=d.execute(self.p,"help")
        self.assertEqual(r.status,"ok")
        self.assertIn("help, capabilities",r.text)
        self.assertNotIn("status",r.text)
        self.fetch.assert_not_called()

    def test_unknown_or_mutation_no_io(self):
        d=self.connected()
        for cmd in ("teach x","status missing","status *","status ..","status alpha beta","providers benchmark"):
            self.assertEqual(d.execute(self.p,cmd).status,"unavailable")
        self.fetch.assert_not_called()

    def test_grants_and_inventory_snapshot(self):
        d=self.connected(Authorization([Grant(self.p,Capability.CATALOG)]))
        self.assertNotIn("status",d.execute(self.p,"capabilities").text)
        self.assertEqual(d.execute(self.p,"status").status,"denied")
        d=self.connected()
        self.repos["alpha"]="Other/Repo"
        d.execute(self.p,"status alpha")
        self.fetch.assert_called_once_with("CodePhrex/Alpha","pulls?state=open&per_page=1","test")

    def test_bad_config_and_failure_redaction(self):
        with self.assertRaises(ValueError):
            Dispatcher(self.auth,connected=True)
        with self.assertRaises(ValueError):
            Dispatcher(self.auth,connected=True,repos={"a":"../Repo"},token="test",fetch=self.fetch)
        self.fetch.side_effect=RuntimeError("credential should not appear")
        r=self.connected().execute(self.p,"status")
        self.assertEqual(r.status,"unavailable")
        self.assertNotIn("credential",r.text)
