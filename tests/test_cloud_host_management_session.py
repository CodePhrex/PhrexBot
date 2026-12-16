import unittest
import test_cloud_renewal_management as fixtures
from standalone_identity import Principal, Realm
from standalone_client_cloud_management import AUTHORITY


class HostSessionTests(unittest.TestCase):
    def setUp(self):
        # Reuse the renewal policy's deterministic fixture, not an OS identity.
        fixture = fixtures.ManagementTests()
        fixture.setUp()
        self.fixture = fixture
        self.manager = fixture.manager
        self.rotation = fixture.rotation
        self.admin = fixture.admin
        self.revoker = fixture.revoker
        self.descriptor = fixture.descriptor

    def test_only_explicit_host_grants_open_session(self):
        for peer in (None, self.fixture.client,
                     Principal(Realm.LOCAL, "machine", "admin"),
                     Principal(Realm.LOCAL, AUTHORITY, "ungranted")):
            with self.assertRaises(PermissionError):
                self.manager.open_host_session(peer)
        self.manager.open_host_session(self.admin).close()

    def test_same_principal_different_connection_cannot_confirm(self):
        first = self.manager.open_host_session(self.admin)
        second = self.manager.open_host_session(self.admin)
        p = first.propose(self.descriptor())
        with self.assertRaises(PermissionError):
            second.confirm(p)
        self.assertEqual(self.rotation.lease(), 0)
        first.confirm(p)
        self.assertEqual(self.rotation.lease(), 1)
        with self.assertRaises(PermissionError):
            first.confirm(p)

    def test_disconnect_cancels_proposal_and_closes_session(self):
        first = self.manager.open_host_session(self.admin)
        p = first.propose(self.descriptor())
        first.close()
        first.close()
        for operation in (lambda: first.confirm(p), first.cancel,
                          lambda: first.propose(self.descriptor()), first.revoke):
            with self.assertRaises(RuntimeError):
                operation()
        second = self.manager.open_host_session(self.admin)
        with self.assertRaises(PermissionError):
            second.confirm(p)
        second.confirm(second.propose(self.descriptor("C")))
        self.assertEqual(self.rotation.lease(), 1)

    def test_expired_session_cleanup_cannot_cancel_new_proposal(self):
        first = self.manager.open_host_session(self.admin)
        first.propose(self.descriptor())
        self.fixture.steady += 60
        second = self.manager.open_host_session(self.admin)
        p = second.propose(self.descriptor("C"))
        first.close()
        second.confirm(p)
        self.assertEqual(self.rotation.lease(), 1)

    def test_expired_confirmation_releases_local_handle(self):
        s = self.manager.open_host_session(self.admin)
        p = s.propose(self.descriptor())
        self.fixture.steady += 60
        with self.assertRaises(PermissionError):
            s.confirm(p)
        s.confirm(s.propose(self.descriptor("C")))
        self.assertEqual(self.rotation.lease(), 1)

    def test_explicit_cancel_and_wrong_handle(self):
        s = self.manager.open_host_session(self.admin)
        p = s.propose(self.descriptor())
        with self.assertRaises(PermissionError):
            s.confirm("wrong")
        self.assertTrue(s.cancel())
        self.assertFalse(s.cancel())
        with self.assertRaises(PermissionError):
            s.confirm(p)
        self.assertEqual(self.rotation.lease(), 0)

    def test_revoke_scope_unchanged(self):
        s = self.manager.open_host_session(self.admin)
        p = s.propose(self.descriptor())
        with self.assertRaises(PermissionError):
            s.revoke()
        r = self.manager.open_host_session(self.revoker)
        with self.assertRaises(PermissionError):
            r.propose(self.descriptor())
        r.revoke()
        with self.assertRaises(PermissionError):
            s.confirm(p)
        self.assertIsNone(self.rotation.lease())

    def test_descriptor_rejects_nonprimitive_fields(self):
        s = self.manager.open_host_session(self.admin)
        class Text(str):
            pass
        d = self.descriptor()
        d["authority"] = Text(d["authority"])
        with self.assertRaises(ValueError):
            s.propose(d)
        self.assertEqual(self.rotation.lease(), 0)
