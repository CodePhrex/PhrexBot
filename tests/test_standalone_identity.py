import unittest
from standalone_identity import Principal, Realm, Capability, Grant, Authorization

class IdentityTests(unittest.TestCase):
    def test_default_deny_and_exact_grant(self):
        p=Principal(Realm.LOCAL,"machine","S-1-5-21-100")
        self.assertFalse(Authorization().permits(p,Capability.CATALOG))
        auth=Authorization([Grant(p,Capability.CATALOG)])
        self.assertTrue(auth.permits(p,Capability.CATALOG))
        self.assertFalse(auth.permits(p,Capability.PROJECT))
        self.assertFalse(auth.permits(p,"catalog.read"))
        self.assertFalse(auth.permits(None,Capability.CATALOG))

    def test_no_implicit_scope_linking(self):
        p=Principal(Realm.LOCAL,"machine","U123")
        auth=Authorization([Grant(p,Capability.PROJECT)])
        for other in (Principal(Realm.SLACK,"machine","U123"),Principal(Realm.CLIENT,"machine","U123"),Principal(Realm.LOCAL,"other","U123"),Principal(Realm.LOCAL,"machine","U124")):
            self.assertFalse(auth.permits(other,Capability.PROJECT))

    def test_invalid_components_and_grants(self):
        for invalid in ("*","","a:b","a/b","a\n","..","a"*129):
            with self.assertRaises(ValueError):
                Principal(Realm.LOCAL,"machine",invalid)
        with self.assertRaises(ValueError):
            Principal("local","machine","user")
        with self.assertRaises(ValueError):
            Grant(Principal(Realm.LOCAL,"machine","user"),"project.read")
        with self.assertRaises(ValueError):
            Authorization([("local","machine","user")])
