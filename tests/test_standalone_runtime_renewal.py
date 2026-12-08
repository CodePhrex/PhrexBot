import unittest
from unittest.mock import Mock
from gateway_auth import new_credential,credential_digest
from standalone_runtime_credentials import issue,parse_descriptor
from standalone_runtime_rotation import RuntimeRotation
from standalone_runtime_renewal import refresh

class ProtectedRenewalTests(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.clock=lambda:self.now
        self.secrets=[]
        self.original=issue(deliver=self.secrets.append,clock=self.clock,lifetime=600)
        self.rotation=RuntimeRotation(parse_descriptor(self.original,clock=self.clock),clock=self.clock)
        self.audit=Mock()

    def test_unchanged_does_not_rotate(self):
        self.assertEqual(refresh(self.rotation,lambda:self.original,self.original,self.audit),self.original)
        self.audit.info.assert_not_called()
        self.audit.warning.assert_not_called()

    def test_new_descriptor_rotates(self):
        fresh=new_credential()
        descriptor=dict(self.original,digest=credential_digest(fresh),expires_at=4600)
        self.assertEqual(refresh(self.rotation,lambda:descriptor,self.original,self.audit),descriptor)
        self.assertIsNone(self.rotation.registry.authenticate("Bearer "+self.secrets[0]))
        self.assertIsNotNone(self.rotation.registry.authenticate("Bearer "+fresh))
        self.audit.info.assert_called_once_with("Diagnostic credential rotated")

    def test_invalid_input_does_not_extend(self):
        bad=dict(self.original,expires_at=99999)
        self.assertEqual(refresh(self.rotation,lambda:bad,self.original,self.audit),self.original)
        self.now=1600
        self.assertIsNone(self.rotation.registry.authenticate("Bearer "+self.secrets[0]))
        self.audit.warning.assert_called_once_with("Diagnostic renewal rejected or unavailable")

    def test_unavailable_source_does_not_extend(self):
        reader=Mock(side_effect=OSError("private"))
        self.assertEqual(refresh(self.rotation,reader,self.original,self.audit),self.original)
        self.audit.warning.assert_called_once_with("Diagnostic renewal rejected or unavailable")
