import unittest
from gateway_auth import Credential, credential_digest
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_client_cloud_policy import AUTHORITY
from standalone_client_cloud_rotation import CloudRotation
from standalone_client_cloud_management import CloudRenewalManager, AUTHORITY as ADMIN


class ManagementTests(unittest.TestCase):
    def setUp(self):
        self.wall = 1000
        self.steady = 20
        self.client = Principal(Realm.CLIENT, AUTHORITY, "a"*32)
        self.admin = Principal(Realm.LOCAL, ADMIN, "admin")
        self.other = Principal(Realm.LOCAL, ADMIN, "other")
        self.revoker = Principal(Realm.LOCAL, ADMIN, "revoker")
        self.rotation = CloudRotation(Credential(credential_digest("A"*43), self.client, 1200),
                                      clock=lambda: self.wall, monotonic_clock=lambda: self.steady)
        self.manager = CloudRenewalManager(self.rotation, Authorization([
            Grant(self.admin, Capability.HOST_CLOUD_RENEW),
            Grant(self.other, Capability.HOST_CLOUD_RENEW),
            Grant(self.revoker, Capability.HOST_CLOUD_REVOKE),
            Grant(self.client, Capability.HOST_CLOUD_RENEW),
        ]), clock=lambda: self.steady)

    def descriptor(self, secret="B", expires=1400):
        return dict(version=1, authority=AUTHORITY, digest=credential_digest(secret*43),
                    subject=self.client.subject, expires_at=expires)

    def test_explicit_authority_and_independent_grants(self):
        for actor in (self.client, self.revoker, Principal(Realm.LOCAL, "machine", "admin"),
                      Principal(Realm.SLACK, ADMIN, "admin"), None):
            with self.assertRaises(PermissionError):
                self.manager.propose(actor, self.descriptor())
        with self.assertRaises(PermissionError):
            self.manager.revoke(self.admin)
        self.assertEqual(self.rotation.lease(), 0)

    def test_proposal_is_nonmutating_owner_bound_and_single_use(self):
        proposal = self.manager.propose(self.admin, self.descriptor())
        self.assertIsNotNone(self.rotation.authenticate("Bearer " + "A"*43))
        self.assertIsNone(self.rotation.authenticate("Bearer " + "B"*43))
        with self.assertRaises(RuntimeError):
            self.manager.propose(self.other, self.descriptor("C"))
        for actor, handle in ((self.other, proposal), (self.admin, "wrong")):
            with self.assertRaises(PermissionError):
                self.manager.confirm(actor, handle)
        self.manager.confirm(self.admin, proposal)
        self.assertEqual(self.rotation.lease(), 1)
        self.assertIsNone(self.rotation.authenticate("Bearer " + "A"*43))
        self.assertIsNotNone(self.rotation.authenticate("Bearer " + "B"*43))
        with self.assertRaises(PermissionError):
            self.manager.confirm(self.admin, proposal)

    def test_snapshot_is_independent_of_caller_mutation(self):
        d = self.descriptor()
        p = self.manager.propose(self.admin, d)
        d.update(self.descriptor("C"))
        self.manager.confirm(self.admin, p)
        self.assertIsNotNone(self.rotation.authenticate("Bearer " + "B"*43))
        self.assertIsNone(self.rotation.authenticate("Bearer " + "C"*43))

    def test_expired_proposal_and_clock_rollback(self):
        p = self.manager.propose(self.admin, self.descriptor())
        self.steady += 60
        with self.assertRaises(PermissionError):
            self.manager.confirm(self.admin, p)
        p = self.manager.propose(self.admin, self.descriptor())
        self.steady -= 1
        with self.assertRaises(RuntimeError):
            self.manager.confirm(self.admin, p)
        self.steady += 1
        with self.assertRaises(PermissionError):
            self.manager.confirm(self.admin, p)
        self.assertEqual(self.rotation.lease(), 0)

    def test_stale_proposal_and_atomic_generation_guard(self):
        p = self.manager.propose(self.admin, self.descriptor())
        self.rotation.replace(self.descriptor("C", 1500))
        with self.assertRaises(PermissionError):
            self.manager.confirm(self.admin, p)
        with self.assertRaises(RuntimeError):
            self.rotation.replace(self.descriptor("D", 1600), expected_generation=0)
        self.assertEqual(self.rotation.lease(), 1)

    def test_terminal_revocation_invalidates_pending(self):
        p = self.manager.propose(self.admin, self.descriptor())
        self.manager.revoke(self.revoker)
        self.assertIsNone(self.rotation.lease())
        with self.assertRaises(PermissionError):
            self.manager.confirm(self.admin, p)
        with self.assertRaises(RuntimeError):
            self.manager.propose(self.admin, self.descriptor())

    def test_invalid_descriptor_and_expired_lifecycle(self):
        for d in (self.descriptor("A"), self.descriptor(expires=1190),
                  dict(self.descriptor(), subject="b"*32), {"secret": "sensitive"}):
            with self.assertRaises(ValueError):
                self.manager.propose(self.admin, d)
        p = self.manager.propose(self.admin, self.descriptor())
        self.wall = 1201
        with self.assertRaises(PermissionError):
            self.manager.confirm(self.admin, p)
        self.assertIsNone(self.rotation.lease())

    def test_fixed_audit_events(self):
        with self.assertLogs("standalone_client_cloud_management", level="INFO") as logs:
            p = self.manager.propose(self.admin, self.descriptor())
            self.manager.confirm(self.admin, p)
            self.manager.revoke(self.revoker)
        self.assertEqual(logs.output, [
            "INFO:standalone_client_cloud_management:cloud_renewal_proposed",
            "INFO:standalone_client_cloud_management:cloud_renewal_confirmed",
            "INFO:standalone_client_cloud_management:cloud_credential_revoked"])
