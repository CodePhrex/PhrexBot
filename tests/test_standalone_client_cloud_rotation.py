import unittest
from unittest.mock import Mock
from gateway_auth import Credential, credential_digest, new_credential
from standalone_identity import Principal, Realm
from standalone_client_cloud_policy import AUTHORITY
from standalone_client_cloud_rotation import CloudRotation
from standalone_client_cloud_lifecycle import report_transition


class CloudRotationTests(unittest.TestCase):
    def setUp(self):
        self.wall, self.steady = 1000, 0
        self.secret = new_credential()
        self.principal = Principal(Realm.CLIENT, AUTHORITY, "a"*32)
        self.original = Credential(credential_digest(self.secret),self.principal,1600)
        self.rotation = CloudRotation(self.original,clock=lambda:self.wall,
                                      monotonic_clock=lambda:self.steady)

    def descriptor(self, secret=None, expiry=2000, subject=None, authority=AUTHORITY):
        return {"version":1,"authority":authority,"digest":credential_digest(secret or new_credential()),
                "subject":subject or self.principal.subject,"expires_at":expiry}

    def auth(self, secret):
        return self.rotation.registry.authenticate("Bearer "+secret)

    def test_renewal_rejects_old_token_and_invalidates_generation(self):
        next_secret=new_credential()
        lease=self.rotation.lease()
        self.assertEqual(lease,0)
        self.rotation.replace(self.descriptor(next_secret))
        self.assertIsNone(self.auth(self.secret))
        self.assertEqual(self.auth(next_secret),self.principal)
        self.assertFalse(self.rotation.is_current(lease))
        self.assertTrue(self.rotation.is_current(1))
        self.assertEqual(self.rotation.status().remaining_seconds,1000)

    def test_misgranted_scope_or_subject_rejected(self):
        for descriptor in (self.descriptor(authority="runtime-diagnostics"),
                           self.descriptor(subject="b"*32),self.descriptor(expiry=1600),
                           self.descriptor(expiry=4601),self.descriptor(self.secret)):
            with self.subTest(descriptor={k:v for k,v in descriptor.items() if k!="digest"}), self.assertRaises(ValueError):
                self.rotation.replace(descriptor)
            self.assertEqual(self.auth(self.secret),self.principal)
            self.assertEqual(self.rotation.lease(),0)

    def test_digest_replay_rejected_after_rotation(self):
        fresh=new_credential()
        self.rotation.replace(self.descriptor(fresh))
        with self.assertRaises(ValueError):
            self.rotation.replace(self.descriptor(self.secret,expiry=2100))
        self.assertEqual(self.auth(fresh),self.principal)

    def test_expiry_cannot_be_bypassed_by_wall_clock_rollback(self):
        self.wall=900
        self.steady=301
        self.assertEqual(self.rotation.status().state,"expiring")
        self.steady=600
        self.assertEqual(self.rotation.status().state,"expired")
        self.assertIsNone(self.auth(self.secret))
        self.assertIsNone(self.rotation.lease())
        with self.assertRaises(RuntimeError):
            self.rotation.replace(self.descriptor(expiry=2100))

    def test_revocation_is_terminal_and_idempotent(self):
        self.rotation.revoke()
        self.rotation.revoke()
        self.assertEqual(self.rotation.status().state,"revoked")
        self.assertEqual(self.rotation.status().generation,1)
        self.assertIsNone(self.auth(self.secret))
        self.assertFalse(self.rotation.is_current(0))
        with self.assertRaises(RuntimeError):
            self.rotation.replace(self.descriptor())

    def test_transition_monitor_has_no_credentials_or_repeated_event(self):
        audit=Mock()
        previous=report_transition(self.rotation,None,audit)
        previous=report_transition(self.rotation,previous,audit)
        audit.info.assert_called_once_with("Standalone cloud credential lifecycle: active")
        self.steady=301
        previous=report_transition(self.rotation,previous,audit)
        self.steady=600
        previous=report_transition(self.rotation,previous,audit)
        self.rotation.revoke()
        report_transition(self.rotation,previous,audit)
        self.assertEqual([call.args[0] for call in audit.warning.call_args_list],[
            "Standalone cloud credential lifecycle: expiring",
            "Standalone cloud credential lifecycle: expired",
            "Standalone cloud credential lifecycle: revoked"])
        self.assertNotIn(self.secret,repr(audit.mock_calls))
        self.assertNotIn(self.original.digest,repr(audit.mock_calls))

    def test_wrong_initial_authority_and_expiry(self):
        invalid=Credential(self.original.digest,Principal(Realm.CLIENT,"runtime-diagnostics","a"*32),1600)
        with self.assertRaises(PermissionError):
            CloudRotation(invalid,clock=lambda:self.wall,monotonic_clock=lambda:self.steady)
        with self.assertRaises(ValueError):
            CloudRotation(Credential(self.original.digest,self.principal,1000),
                          clock=lambda:self.wall,monotonic_clock=lambda:self.steady)

    def test_forward_clock_jump_then_rollback_cannot_pause_lifetime(self):
        self.wall=1500
        self.assertEqual(self.rotation.status().remaining_seconds,100)
        self.wall=900
        self.steady=100
        self.assertEqual(self.rotation.status().state,"expired")
        self.assertIsNone(self.auth(self.secret))

    def test_bounded_renewal_history(self):
        from unittest.mock import patch
        first=new_credential()
        with patch("standalone_client_cloud_rotation.MAX_RENEWALS",1):
            self.rotation.replace(self.descriptor(first))
            with self.assertRaises(RuntimeError):
                self.rotation.replace(self.descriptor(expiry=2100))
        self.assertEqual(self.auth(first),self.principal)
