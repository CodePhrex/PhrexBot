"""Host-only in-memory cloud credential lifecycle; no management endpoint.

A trusted, separately authenticated administrator must supply the replacement
descriptor through an independently protected management channel. This module
does not provision credentials, read/write registry keys, or install services.
"""
from dataclasses import dataclass
from threading import RLock
from time import time, monotonic
from gateway_auth import Credential, CredentialRegistry
from standalone_identity import Authorization, Grant, Capability, Principal
from standalone_client_cloud_policy import require_client_probe
from standalone_client_cloud_credentials import parse_descriptor

MAX_RENEWALS = 128
EXPIRING_SECONDS = 300


class _GuardedClock:
    """Effective time never goes backwards or pauses when the wall clock rolls back."""
    def __init__(self, wall, steady):
        self._wall, self._steady = wall, steady
        self._lock = RLock()
        self._last, self._last_steady = wall(), steady()

    def __call__(self):
        with self._lock:
            steady = self._steady()
            self._last = max(self._last + max(0, steady-self._last_steady), self._wall())
            self._last_steady = max(self._last_steady, steady)
            return self._last


@dataclass(frozen=True)
class CloudCredentialStatus:
    state: str
    remaining_seconds: int
    generation: int


@dataclass(frozen=True)
class CloudAdmission:
    principal: Principal
    generation: int


class CloudRotation:
    """Fixed principal, bounded digest history, fail-closed expiration and revocation.

    A generation lease is for trusted asynchronous host work only. It cannot
    authenticate a caller. Integration must bind admission and results to the
    authenticated generation rather than simply comparing equal principal IDs.
    """
    def __init__(self, initial, *, clock=time, monotonic_clock=monotonic):
        if type(initial) is not Credential:
            raise ValueError("Explicit initial cloud credential required")
        authorization = Authorization([Grant(initial.principal, Capability.CLIENT_CLOUD_VERIFY)])
        require_client_probe(authorization, initial.principal)
        self._clock = _GuardedClock(clock, monotonic_clock)
        now = self._clock()
        if not now < initial.expires_at <= now+3600:
            raise ValueError("Invalid initial cloud expiry")
        self._lock = RLock()
        self._principal = initial.principal
        self._current = initial
        self._seen = {initial.digest}
        self._generation = 0
        self._revoked = False
        self.registry = CredentialRegistry([initial], clock=self._clock)

    def _status(self):
        remaining = max(0, self._current.expires_at-self._clock())
        if self._revoked:
            return CloudCredentialStatus("revoked",0,self._generation)
        if remaining <= 0:
            return CloudCredentialStatus("expired",0,self._generation)
        return CloudCredentialStatus("expiring" if remaining <= EXPIRING_SECONDS else "active",
                                     int(remaining),self._generation)

    def status(self):
        with self._lock:
            return self._status()

    def lease(self):
        """Return the active generation to trusted host code, or None."""
        with self._lock:
            return self._generation if self._status().state in ("active","expiring") else None

    def is_current(self, generation):
        with self._lock:
            return type(generation) is int and generation == self.lease()

    def authenticate(self, authorization_header):
        """Authenticate the bearer and capture its generation under one host lock."""
        with self._lock:
            generation = self.lease()
            if generation is None:
                return None
            principal = self.registry.authenticate(authorization_header)
            if principal != self._principal or not self.is_current(generation):
                return None
            return CloudAdmission(principal, generation)

    def _validate_replacement(self, descriptor, expected_generation):
        if self._status().state not in ("active","expiring"):
            raise RuntimeError("Cloud credential lifecycle inactive")
        if expected_generation is not None and not self.is_current(expected_generation):
            raise RuntimeError("Cloud credential generation changed")
        if self._generation >= MAX_RENEWALS:
            raise RuntimeError("Cloud credential renewal limit reached")
        record = parse_descriptor(descriptor, clock=self._clock)
        if record.principal != self._principal:
            raise ValueError("Cloud principal cannot change")
        if record.digest in self._seen:
            raise ValueError("Fresh cloud credential required")
        if record.expires_at <= self._current.expires_at:
            raise ValueError("Renewal must extend cloud expiry")
        return record

    def preview_replacement(self, descriptor):
        """Validate without mutation; return an internal generation for confirmation."""
        with self._lock:
            self._validate_replacement(descriptor, None)
            return self._generation

    def replace(self, descriptor, *, expected_generation=None):
        """Trusted host only: validate and replace under the same lock."""
        with self._lock:
            record = self._validate_replacement(descriptor, expected_generation)
            # Retain old access only until the validated replacement is ready.
            self.registry.replace([record])
            self._current = record
            self._seen.add(record.digest)
            self._generation += 1

    def revoke(self):
        """Terminal revocation; a new independently authorized lifecycle is required."""
        with self._lock:
            if not self._revoked:
                self.registry.replace([])
                self._revoked = True
                self._generation += 1

    close = revoke
