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

    def _prune(self):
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

    def revoke(self, principal):
        self._require(principal, Capability.HOST_CLOUD_REVOKE)
        with self._lock:
            self._pending = None
            self._rotation.revoke()
            _LOG.info("cloud_credential_revoked")
