import unittest
from gateway_auth import new_credential, credential_digest
from standalone_runtime_credentials import issue, parse_descriptor
from standalone_runtime_rotation import RuntimeRotation

class RuntimeRotationTests(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.clock=lambda:self.now
        secrets=[]
        self.initial=issue(deliver=secrets.append,clock=self.clock,lifetime=600)
        self.secret=secrets[0]
        self.rotation=RuntimeRotation(parse_descriptor(self.initial,clock=self.clock),clock=self.clock)

    def replacement(self):
        secret=new_credential()
        return secret,dict(self.initial,digest=credential_digest(secret),expires_at=self.now+3600)

    def test_rotation_revokes_previous(self):
        self.now=1500
        secret,descriptor=self.replacement()
        self.rotation.replace(descriptor)
        self.assertIsNone(self.rotation.registry.authenticate("Bearer "+self.secret))
        self.assertIsNotNone(self.rotation.registry.authenticate("Bearer "+secret))
        self.assertEqual(self.rotation.remaining(),3600)

    def test_reject_identity_change_and_replay(self):
        secret,descriptor=self.replacement()
        with self.assertRaises(ValueError):
            self.rotation.replace(dict(descriptor,subject="0"*32))
        with self.assertRaises(ValueError):
            self.rotation.replace(dict(descriptor,digest=self.initial["digest"]))
        self.assertIsNotNone(self.rotation.registry.authenticate("Bearer "+self.secret))

    def test_reject_invalid_expiry(self):
        secret,descriptor=self.replacement()
        with self.assertRaises(ValueError):
            self.rotation.replace(dict(descriptor,expires_at=self.now+3601))
        with self.assertRaises(ValueError):
            self.rotation.replace(dict(descriptor,expires_at=self.initial["expires_at"]))

    def test_expiration_and_trusted_recovery(self):
        self.now=1600
        self.assertEqual(self.rotation.remaining(),0)
        self.assertIsNone(self.rotation.registry.authenticate("Bearer "+self.secret))
        secret,descriptor=self.replacement()
        self.rotation.replace(descriptor)
        self.assertIsNotNone(self.rotation.registry.authenticate("Bearer "+secret))

    def test_close_is_terminal(self):
        self.rotation.close()
        self.assertEqual(self.rotation.remaining(),0)
        self.assertIsNone(self.rotation.registry.authenticate("Bearer "+self.secret))
        with self.assertRaises(RuntimeError):
            self.rotation.replace(self.replacement()[1])
