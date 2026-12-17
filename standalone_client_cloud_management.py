"""Unregistered host-only renewal policy; not an authenticator or endpoint.

Only a separately authenticated host adapter may supply a principal. It must
construct this manager with a fixed independently administered authorization.
No command, Slack, client, credential store or production binding is provided.
"""
from dataclasses import dataclass, field
from logging import getLogger
from secrets import token_hex
from threading import RLock
from time import monotonic
from math import isfinite

from standalone_identity import Authorization, Capability, Principal, Realm
from standalone_client_cloud_rotation import CloudRotation

AUTHORITY = "cloud-credential-admin"
APPROVAL_SECONDS = 60
_LOG = getLogger(__name__)


@dataclass(frozen=True)
class _Pending:
    identifier: str
    owner: Principal
    generation: int
    deadline: float
    descriptor: dict = field(repr=False)


class CloudRenewalManager:
    """Single pending proposal, same-admin explicit confirmation, terminal revoke.

    The ID is a correlation handle, not authentication or a second factor.
    Audit events contain fixed text only, never descriptors or principal IDs.
    """
    def __init__(self, rotation, authorization, *, clock=monotonic):
        if type(rotation) is not CloudRotation or type(authorization) is not Authorization:
            raise ValueError("Explicit host rotation and authorization required")
        self._rotation = rotation
        self._authorization = authorization
        self._clock = clock
        self._last = self._read_clock()
        self._pending = None
        self._closed = False
        self._lock = RLock()

    def _read_clock(self):
        value = self._clock()
        if type(value) not in (int, float) or not isfinite(value):
            raise RuntimeError("Management clock unavailable")
        return value

    def _require(self, principal, capability):
        if (type(principal) is not Principal or principal.realm is not Realm.LOCAL
                or principal.authority != AUTHORITY
                or not self._authorization.permits(principal, capability)):
            _LOG.warning("cloud_management_denied")
            raise PermissionError("Cloud credential management not authorized")

    def _require_open(self):
        if self._closed:
            raise RuntimeError("Cloud management controller closed")

    def _prune(self):
        self._require_open()
        now = self._read_clock()
        if now < self._last:
            self._pending = None
            raise RuntimeError("Management clock rollback")
        self._last = now
        if self._pending is not None and (
                now >= self._pending.deadline or not self._rotation.is_current(self._pending.generation)):
            self._pending = None
            _LOG.info("cloud_renewal_invalidated")
        return now

    def propose(self, principal, descriptor):
        self._require(principal, Capability.HOST_CLOUD_RENEW)
        with self._lock:
            now = self._prune()
            if self._pending is not None:
                raise RuntimeError("Cloud renewal already pending")
            if type(descriptor) is not dict:
                raise ValueError("Invalid cloud credential descriptor")
            snapshot = dict(descriptor)
            if any(type(key) is not str or type(value) not in (str, int)
                   for key, value in snapshot.items()):
                raise ValueError("Invalid cloud credential descriptor")
            generation = self._rotation.preview_replacement(snapshot)
            identifier = token_hex(16)
            self._pending = _Pending(identifier, principal, generation, now + APPROVAL_SECONDS, snapshot)
            _LOG.info("cloud_renewal_proposed")
            return identifier

    def confirm(self, principal, identifier):
        self._require(principal, Capability.HOST_CLOUD_RENEW)
        with self._lock:
            self._prune()
            pending = self._pending
            if (pending is None or type(identifier) is not str
                    or pending.identifier != identifier or pending.owner != principal):
                _LOG.warning("cloud_renewal_confirmation_denied")
                raise PermissionError("No matching cloud renewal approval")
            # Consume before attempting mutation. Revalidation and generation check
            # happen atomically inside the rotation controller.
            self._pending = None
            try:
                self._rotation.replace(pending.descriptor, expected_generation=pending.generation)
            except (ValueError, RuntimeError):
                _LOG.warning("cloud_renewal_rejected")
                raise
            _LOG.info("cloud_renewal_confirmed")

    def cancel(self, principal, identifier):
        """Cancel only the exact owner's pending proposal, even after expiry."""
        self._require(principal, Capability.HOST_CLOUD_RENEW)
        with self._lock:
            pending = self._pending
            if (pending is None or type(identifier) is not str
                    or pending.identifier != identifier or pending.owner != principal):
                return False
            self._pending = None
            _LOG.info("cloud_renewal_cancelled")
            return True

    def open_host_session(self, principal):
        """Trusted adapter only, after independent authentication of the peer."""
        if (type(principal) is not Principal or principal.realm is not Realm.LOCAL
                or principal.authority != AUTHORITY
                or not any(self._authorization.permits(principal, cap) for cap in
                           (Capability.HOST_CLOUD_RENEW, Capability.HOST_CLOUD_REVOKE))):
            _LOG.warning("cloud_management_denied")
            raise PermissionError("Cloud credential management not authorized")
        with self._lock:
            self._require_open()
            return _HostSession(self, principal)

    def revoke(self, principal):
        self._require(principal, Capability.HOST_CLOUD_REVOKE)
        with self._lock:
            self._require_open()
            self._pending = None
            self._rotation.revoke()
            _LOG.info("cloud_credential_revoked")


    def close(self):
        """Invalidate all management sessions; does not reactivate/revoke data access.

        The host owns the separate rotation lifecycle. A policy change requires
        closing this manager before constructing one with a new trusted policy.
        """
        with self._lock:
            if not self._closed:
                self._closed = True
                self._pending = None
                _LOG.info("cloud_management_closed")


class _HostSession:
    """Connection-bound source contract, not a transport or authenticator.

    Host must create one instance per independently authenticated connection,
    revalidate peer authorization as required, and close on disconnect.
    """
    def __init__(self, manager, principal):
        self._manager = manager
        self._principal = principal
        self._identifier = None
        self._closed = False
        self._lock = RLock()

    def _require_open(self):
        if self._closed:
            raise RuntimeError("Cloud management session closed")

    def propose(self, descriptor):
        with self._lock:
            self._require_open()
            if self._identifier is not None:
                raise RuntimeError("Session already has a renewal proposal")
            self._identifier = self._manager.propose(self._principal, descriptor)
            return self._identifier

    def confirm(self, identifier):
        with self._lock:
            self._require_open()
            if (self._identifier is None or type(identifier) is not str
                    or self._identifier != identifier):
                _LOG.warning("cloud_session_confirmation_denied")
                raise PermissionError("No matching session approval")
            try:
                self._manager.confirm(self._principal, identifier)
            finally:
                # Clear even on stale or invalid proposals; manager cancellation
                # never affects another connection's proposal.
                self._manager.cancel(self._principal, identifier)
                self._identifier = None

    def cancel(self):
        with self._lock:
            self._require_open()
            if self._identifier is None:
                return False
            identifier, self._identifier = self._identifier, None
            return self._manager.cancel(self._principal, identifier)

    def revoke(self):
        with self._lock:
            self._require_open()
            self._manager.revoke(self._principal)
            self._identifier = None

    def close(self):
        with self._lock:
            if not self._closed:
                self._closed = True
                if self._identifier is not None:
                    identifier, self._identifier = self._identifier, None
                    self._manager.cancel(self._principal, identifier)

    def __enter__(self):
        with self._lock:
            self._require_open()
            return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
