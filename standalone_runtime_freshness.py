"""Client-side observation freshness, not a claim of credential validity."""
from time import monotonic

class RuntimeObservation:
    def __init__(self, *, enabled, clock=monotonic):
        self.enabled=enabled
        self.clock=clock
        self.status=None
        self.observed_at=None

    def record(self, status):
        if not self.enabled:
            return
        self.status=status if status in ("ok","denied") else "unavailable"
        self.observed_at=self.clock()

    def label(self):
        if not self.enabled:
            return "disabled"
        if self.observed_at is None:
            return "not checked"
        age=max(0,int(self.clock()-self.observed_at))
        detail={"ok":"last snapshot received","denied":"access denied",
                "unavailable":"unavailable"}[self.status]
        if age>=300:
            detail="stale; "+detail
        return f"{detail} ({age}s ago; current credential validity unverified)"
