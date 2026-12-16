"""Source-level acceptance with a fake peer authenticator, never real OS auth."""
import unittest
from threading import Barrier, Thread
from unittest.mock import Mock

import test_cloud_renewal_management as fixtures
from standalone_identity import Authorization, Capability, Grant
from standalone_client_cloud_management import CloudRenewalManager


class _SimulatedAdapter:
    """Test-only connection lifecycle; caller cannot specify an identity."""
    def __init__(self, manager, authenticate):
        self.manager = manager
        self.authenticate = authenticate

    def connect(self, connection):
        # Unlike a production transport, this uses opaque fixture keys and a mock.
        principal = self.authenticate(connection)
        if principal is None:
            raise PermissionError("Unauthenticated test peer")
        return self.manager.open_host_session(principal)


class AdapterAcceptanceTests(unittest.TestCase):
    def setUp(self):
        f = fixtures.ManagementTests()
        f.setUp()
        self.f = f
        self.manager = f.manager
        self.rotation = f.rotation
        self.local, self.remote, self.unknown = object(), object(), object()
        peers = {self.local: f.admin, self.remote: None, self.unknown: None}
        self.auth = Mock(side_effect=lambda connection: peers.get(connection))
        self.adapter = _SimulatedAdapter(self.manager, self.auth)

    def test_unauthenticated_remote_and_unknown_simulations(self):
        for connection in (self.remote, self.unknown):
            with self.assertRaises(PermissionError):
                self.adapter.connect(connection)
        self.assertEqual(self.rotation.lease(), 0)

    def test_authenticated_identity_not_taken_from_proposal(self):
        with self.adapter.connect(self.local) as session:
            invalid = dict(self.f.descriptor(), principal="other")
            with self.assertRaises(ValueError):
                session.propose(invalid)
            session.confirm(session.propose(self.f.descriptor()))
        self.auth.assert_called_once_with(self.local)
        self.assertEqual(self.rotation.lease(), 1)

    def test_authentication_failure_does_not_open_session(self):
        self.auth.side_effect = RuntimeError("simulated auth failure")
        with self.assertRaises(RuntimeError):
            self.adapter.connect(self.local)
        self.assertEqual(self.rotation.lease(), 0)

    def test_exception_disconnect_cancels(self):
        with self.assertRaisesRegex(ValueError, "simulated transport failure"):
            with self.adapter.connect(self.local) as session:
                handle = session.propose(self.f.descriptor())
                raise ValueError("simulated transport failure")
        with self.adapter.connect(self.local) as new:
            with self.assertRaises(PermissionError):
                new.confirm(handle)
            new.confirm(new.propose(self.f.descriptor("C")))
        self.assertEqual(self.rotation.lease(), 1)

    def test_policy_shutdown_invalidates_existing_sessions(self):
        session = self.adapter.connect(self.local)
        p = session.propose(self.f.descriptor())
        self.manager.close()
        self.manager.close()
        with self.assertRaises(RuntimeError):
            session.confirm(p)
        with self.assertRaises(RuntimeError):
            session.propose(self.f.descriptor())
        with self.assertRaises(RuntimeError):
            self.adapter.connect(self.local)
        with self.assertRaises(RuntimeError):
            self.manager.revoke(self.f.revoker)
        session.close()
        # Management-only shutdown is distinct from credential revocation.
        self.assertEqual(self.rotation.lease(), 0)
        new = CloudRenewalManager(self.rotation, Authorization([
            Grant(self.f.revoker, Capability.HOST_CLOUD_REVOKE)
        ]), clock=lambda: self.f.steady)
        with self.assertRaises(PermissionError):
            new.open_host_session(self.f.admin)
        new.revoke(self.f.revoker)
        self.assertIsNone(self.rotation.lease())

    def test_confirm_close_race_is_serialized(self):
        session = self.adapter.connect(self.local)
        p = session.propose(self.f.descriptor())
        barrier = Barrier(2)
        outcomes = []

        def confirm():
            barrier.wait(timeout=3)
            try:
                session.confirm(p)
                outcomes.append("confirmed")
            except RuntimeError:
                outcomes.append("closed")

        worker = Thread(target=confirm, daemon=True)
        worker.start()
        barrier.wait(timeout=3)
        self.manager.close()
        worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(self.rotation.lease(), 1 if outcomes == ["confirmed"] else 0)
        with self.assertRaises(RuntimeError):
            self.manager.open_host_session(self.f.admin)
        session.close()
