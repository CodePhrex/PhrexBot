import unittest
from standalone_identity import Principal, Realm, Authorization, Grant, Capability
from gateway_auth import Credential, CredentialRegistry, new_credential, credential_digest

class GatewayAuthTests(unittest.TestCase):
    def setUp(self):
        self.secret = new_credential()
        self.p = Principal(Realm.CLIENT,"local-gateway","cli")
        self.now = 100
        self.record = Credential(credential_digest(self.secret),self.p,110)
        self.registry = CredentialRegistry([self.record],clock=lambda:self.now)

    def test_valid_invalid_and_expiry(self):
        self.assertEqual(self.registry.authenticate("Bearer "+self.secret),self.p)
        for header in (None,123,"","Basic "+self.secret,"Bearer "+new_credential(),
                       "Bearer "+self.secret+" ","Bearer "+self.secret+"\n"):
            self.assertIsNone(self.registry.authenticate(header))
        self.now=110
        self.assertIsNone(self.registry.authenticate("Bearer "+self.secret))

    def test_revoke_and_rotate(self):
        self.registry.replace([])
        self.assertIsNone(self.registry.authenticate("Bearer "+self.secret))
        fresh=new_credential()
        self.registry.replace([Credential(credential_digest(fresh),self.p,120)])
        self.assertEqual(self.registry.authenticate("Bearer "+fresh),self.p)
        self.assertIsNone(self.registry.authenticate("Bearer "+self.secret))

    def test_validation(self):
        for realm in (Realm.SLACK,Realm.LOCAL):
            with self.assertRaises(ValueError):
                Credential(self.record.digest,Principal(realm,"local-gateway","cli"),110)
        with self.assertRaises(ValueError):
            Credential(self.secret,self.p,110)
        with self.assertRaises(ValueError):
            Credential(self.record.digest,self.p,True)
        with self.assertRaises(ValueError):
            self.registry.replace([self.record,self.record])
        self.assertEqual(self.registry.authenticate("Bearer "+self.secret),self.p)

    def test_authentication_is_not_authorization(self):
        p=self.registry.authenticate("Bearer "+self.secret)
        self.assertFalse(Authorization().permits(p,Capability.PROJECT))
        other=Principal(Realm.SLACK,p.authority,p.subject)
        a=Authorization([Grant(other,Capability.PROJECT)])
        self.assertFalse(a.permits(p,Capability.PROJECT))
        self.assertTrue(Authorization([Grant(p,Capability.CATALOG)]).permits(p,Capability.CATALOG))
