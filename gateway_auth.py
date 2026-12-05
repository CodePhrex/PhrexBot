"""PS-02B: verify explicitly provisioned high-entropy client credentials.

In-memory digest registry only. The trusted host provisions records and
replaces the registry to revoke credentials. No file, environment or network
access. Never accept a principal or permission from an untrusted request.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe
from threading import RLock
from time import time
import re
from standalone_identity import Principal, Realm

TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
DIGEST = re.compile(r"[0-9a-f]{64}")

def new_credential():
    """Return a fresh 256-bit secret. Host must deliver it securely."""
    return token_urlsafe(32)

def credential_digest(secret):
    if type(secret) is not str or not TOKEN.fullmatch(secret):
        raise ValueError("Invalid credential")
    return sha256(secret.encode("ascii")).hexdigest()

@dataclass(frozen=True)
class Credential:
    digest: str
    principal: Principal
    expires_at: int

    def __post_init__(self):
        if type(self.digest) is not str or not DIGEST.fullmatch(self.digest):
            raise ValueError("Invalid credential digest")
        if type(self.principal) is not Principal or self.principal.realm is not Realm.CLIENT:
            raise ValueError("Expected independent client identity")
        if type(self.expires_at) is not int or self.expires_at <= 0:
            raise ValueError("Invalid credential expiry")

class CredentialRegistry:
    def __init__(self, records=(), *, clock=time):
        self._lock = RLock()
        self._clock = clock
        self.replace(records)

    def replace(self, records):
        entries = tuple(records)
        if len(entries)>64 or any(type(r) is not Credential for r in entries):
            raise ValueError("Invalid credential registry")
        if len({r.digest for r in entries}) != len(entries):
            raise ValueError("Duplicate credential digest")
        with self._lock:
            self._records = entries

    def authenticate(self, authorization_header):
        if type(authorization_header) is not str or not authorization_header.startswith("Bearer "):
            return None
        try:
            digest = credential_digest(authorization_header[7:])
        except ValueError:
            return None
        with self._lock:
            now = self._clock()
            matched = None
            # Compare every registered digest; never expose identity on expiry.
            for record in self._records:
                equal = compare_digest(record.digest,digest)
                if equal and now < record.expires_at:
                    matched = record.principal
            return matched
