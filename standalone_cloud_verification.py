"""Explicit administrator-requested cloud inference observation.

No local fallback, arbitrary prompt, conversation context or fabricated identity.
Uses the existing authorized, quota-controlled provider adapter.
"""
from dataclasses import dataclass
from time import monotonic
from threading import Lock

PROBE_PROMPT = "hello"

@dataclass(frozen=True)
class CloudObservation:
    state: str
    elapsed_ms: int | None = None

class CloudVerifier:
    def __init__(self, cloud, *, clock=monotonic):
        self._cloud=cloud
        self._clock=clock
        self._lock=Lock()

    def verify(self, *, user_id, team_id, expected_team, administrators):
        if (not expected_team or team_id != expected_team or not user_id
                or user_id == "*" or user_id not in administrators):
            raise PermissionError("Administrator required")
        if self._cloud is None:
            return CloudObservation("not configured")
        if not self._lock.acquire(blocking=False):
            return CloudObservation("busy")
        try:
            started=self._clock()
            try:
                answer=self._cloud.answer(PROBE_PROMPT, user_id=user_id,
                    team_id=team_id, expected_team=expected_team,
                    administrators=administrators, public_approved=True)
                if not isinstance(answer,str) or not answer.strip():
                    raise ValueError("Empty cloud response")
                state="inference verified"
            except Exception:
                state="inference unverified"
            elapsed=max(0,int((self._clock()-started)*1000))
            return CloudObservation(state,elapsed)
        finally:
            self._lock.release()
