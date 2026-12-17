import unittest
from unittest.mock import Mock
from standalone_runtime_credentials import issue
from standalone_runtime_publisher import publish
from gateway_auth import credential_digest

class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.secrets=[]
        self.old=issue(deliver=self.secrets.append,clock=lambda:1000,lifetime=600)
        self.writer=Mock()
        self.deliver=Mock()
        self.remove=Mock()
        self.options=dict(reader=lambda:self.old,writer=self.writer,authorize=lambda:True,
            deliver=self.deliver,previous_secret=lambda:self.secrets[0],
            remove=self.remove,clock=lambda:1601)

    def test_expired_credential_can_be_replaced_by_admin(self):
        self.assertEqual(publish(**self.options),5201)
        descriptor=self.writer.call_args.args[0]
        secret=self.deliver.call_args.args[0]
        self.assertEqual(descriptor["subject"],self.old["subject"])
        self.assertEqual(descriptor["digest"],credential_digest(secret))
        self.assertNotIn(secret,str(descriptor))

    def test_nonadmin_cannot_read_or_write(self):
        reader=Mock()
        self.options.update(authorize=lambda:False,reader=reader)
        with self.assertRaises(PermissionError):
            publish(**self.options)
        reader.assert_not_called()
        self.writer.assert_not_called()
        self.deliver.assert_not_called()

    def test_failed_write_restores_prior_secret(self):
        self.writer.side_effect=OSError()
        with self.assertRaises(OSError):
            publish(**self.options)
        self.assertEqual(self.deliver.call_args.args[0],self.secrets[0])
        self.assertEqual(self.deliver.call_count,2)

    def test_no_renewal_without_extended_expiry(self):
        self.options["clock"]=lambda:-2000
        with self.assertRaises(ValueError):
            publish(**self.options)
        self.writer.assert_not_called()
        self.deliver.assert_not_called()
