"""Trusted host credential rotation; not exposed to gateway clients."""
from threading import RLock
from time import time
from gateway_auth import Credential, CredentialRegistry
from standalone_runtime_credentials import parse_descriptor

class RuntimeRotation:
    """Keep the authorized principal fixed and replace its digest atomically.

    A trusted host must authenticate the administrator and obtain the descriptor
    via its own protected management channel. This class opens no such channel.
    """
    def __init__(self, initial, *, clock=time):
        if type(initial) is not Credential:
            raise ValueError("Initial diagnostic credential required")
        if initial.principal.authority != "runtime-diagnostics":
            raise ValueError("Diagnostic principal required")
        if not clock() < initial.expires_at <= clock()+3600:
            raise ValueError("Invalid initial expiry")
        self._lock=RLock()
        self._clock=clock
        self._principal=initial.principal
        self._current=initial
        self._closed=False
        self.registry=CredentialRegistry([initial],clock=clock)

    def replace(self, descriptor):
        with self._lock:
            if self._closed:
                raise RuntimeError("Diagnostic rotation closed")
            record=parse_descriptor(descriptor,clock=self._clock)
            if record.principal != self._principal:
                raise ValueError("Diagnostic identity cannot change")
            if record.digest == self._current.digest:
                raise ValueError("Fresh credential required")
            if record.expires_at <= self._current.expires_at:
                raise ValueError("Renewal must extend expiry")
            self.registry.replace([record])
            self._current=record

    def remaining(self):
        with self._lock:
            return 0 if self._closed else max(0,int(self._current.expires_at-self._clock()))

    def close(self):
        with self._lock:
            self._closed=True
            self.registry.replace([])
