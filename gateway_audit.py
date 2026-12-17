"""Bounded in-memory gateway audit and global request admission.

Host integration is separate. No raw command, credential, or response text
is retained. Audit records are operational observations, not durable evidence.
"""
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from time import monotonic
from standalone_identity import Principal
from standalone_capabilities import resolve
from gateway_protocol import check_id

OUTCOMES=frozenset(("ok","denied","unavailable","invalid","error","rate_limited"))
@dataclass(frozen=True)
class AuditEvent:
    timestamp: str
    request_id: str
    identity: tuple
    action: str
    outcome: str
    duration_ms: int

class GatewayAudit:
    def __init__(self, capacity=512):
        if type(capacity) is not int or not 1<=capacity<=4096:
            raise ValueError("Invalid audit capacity")
        self._events=deque(maxlen=capacity)
        self._lock=Lock()

    def record(self, request_id, principal, command, outcome, duration_ms):
        check_id(request_id)
        if type(principal) is not Principal or type(outcome) is not str or outcome not in OUTCOMES:
            raise ValueError("Invalid audit event")
        if type(duration_ms) is not int or not 0<=duration_ms<=86400000:
            raise ValueError("Invalid execution duration")
        resolved=resolve(command,knowledge=True)
        action=resolved[0].action if resolved else "unknown"
        event=AuditEvent(datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                         request_id,principal.key,action,outcome,duration_ms)
        with self._lock:
            self._events.append(event)
        return event

    def snapshot(self):
        with self._lock:
            return tuple(self._events)

class RequestBudget:
    """Global sliding-window admission; no unbounded per-client state."""
    def __init__(self, limit=30, window_seconds=60, *, clock=monotonic):
        if type(limit) is not int or not 1<=limit<=1000:
            raise ValueError("Invalid request limit")
        if type(window_seconds) is not int or not 1<=window_seconds<=3600:
            raise ValueError("Invalid window")
        self._limit=limit
        self._window=window_seconds
        self._clock=clock
        self._accepted=deque()
        self._lock=Lock()

    def admit(self):
        with self._lock:
            now=self._clock()
            while self._accepted and self._accepted[0]<=now-self._window:
                self._accepted.popleft()
            if len(self._accepted)>=self._limit:
                return False
            self._accepted.append(now)
            return True
