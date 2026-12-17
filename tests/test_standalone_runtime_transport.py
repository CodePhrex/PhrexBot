import unittest
from gateway_auth import Credential, credential_digest, new_credential
from standalone_identity import Principal, Realm
from standalone_runtime_credentials import AUTHORITY
from standalone_cli import connected
from standalone_runtime_transport import diagnostic_transport

class DiagnosticTransportTests(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.secret=new_credential()
        self.credential=Credential(credential_digest(self.secret),
                                   Principal(Realm.CLIENT,AUTHORITY,"test"),1600)
        self.calls=0

    def snapshot(self):
        self.calls+=1
        return dict(runtime="responsive",local_model="available",cloud="unknown",sentinel="unknown")

    def transport(self):
        return diagnostic_transport(credential=self.credential,snapshot=self.snapshot,
                                    clock=lambda:self.now)

    def test_loopback_authorization_and_scope(self):
        with self.transport() as port:
            self.assertEqual(connected("runtime-health",port,new_credential()).status,"denied")
            self.assertEqual(connected("status",port,self.secret).status,"denied")
            self.assertEqual(self.calls,0)
            result=connected("runtime-health",port,self.secret)
            self.assertEqual(result.status,"ok")
            self.assertIn("Production runtime: responsive",result.text)
            self.assertEqual(self.calls,1)

    def test_expired_credential_rejected(self):
        with self.transport() as port:
            self.now=1600
            self.assertEqual(connected("runtime-health",port,self.secret).status,"denied")
            self.assertEqual(self.calls,0)

    def test_invalid_lifetime(self):
        self.now=1600
        with self.assertRaises(ValueError):
            with self.transport(): pass
        self.now=-3000
        with self.assertRaises(ValueError):
            with self.transport(): pass

    def test_noncanonical_authority_rejected(self):
        self.credential=Credential(credential_digest(self.secret),
                                   Principal(Realm.CLIENT,"diagnostics","test"),1600)
        with self.assertRaisesRegex(ValueError,"Diagnostic principal required"):
            with self.transport():
                self.fail("Noncanonical authority must not start a listener")
        self.assertEqual(self.calls,0)
