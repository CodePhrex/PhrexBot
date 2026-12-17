import unittest
from unittest.mock import patch
import standalone_runtime_credentials as c
from gateway_auth import credential_digest

class RuntimeCredentialTests(unittest.TestCase):
    def test_delivery_and_descriptor(self):
        delivered=[]
        descriptor=c.issue(deliver=delivered.append,clock=lambda:1000,lifetime=600)
        self.assertEqual(len(delivered),1)
        self.assertNotIn(delivered[0],str(descriptor))
        record=c.parse_descriptor(descriptor,clock=lambda:1000)
        self.assertEqual(record.digest,credential_digest(delivered[0]))
        self.assertEqual(record.expires_at,1600)
        self.assertEqual(record.principal.authority,c.AUTHORITY)

    def test_bad_lifetime(self):
        for n in (0,3601,True):
            with self.assertRaises(ValueError):
                c.issue(deliver=lambda _:self.fail("Unexpected delivery"), lifetime=n)

    def test_expiry_and_extra_fields(self):
        d=c.issue(deliver=lambda _:None,clock=lambda:1000,lifetime=10)
        with self.assertRaises(ValueError):
            c.parse_descriptor(d,clock=lambda:1010)
        with self.assertRaises(ValueError):
            c.parse_descriptor(dict(d,token="secret"),clock=lambda:1000)

    def test_protected_target_is_independent(self):
        import standalone_credentials as projects
        self.assertNotEqual(c.TARGET,projects.TARGET)
        with patch.object(c,"_save") as save:
            c.issue(clock=lambda:1000)
            self.assertEqual(save.call_args.args[0],c.TARGET)

    def test_failed_delivery_does_not_issue_descriptor(self):
        def fail(_):
            raise OSError("write failed")
        with self.assertRaises(OSError):
            c.issue(deliver=fail)
