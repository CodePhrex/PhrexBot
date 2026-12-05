"""Coordinate cooperative shutdown without forcing process termination."""
from time import monotonic, sleep
from shutdown_contract import run_cooperative

class DrainTimeout(RuntimeError):
    pass

def drain(registry, seconds=10, clock=monotonic, pause=sleep):
    if not 0 < seconds <= 15:
        raise ValueError("invalid drain budget")
    registry.begin_shutdown()
    deadline = clock() + seconds
    while registry.active_count():
        remaining = deadline - clock()
        if remaining <= 0:
            raise DrainTimeout("Inference requests remain active")
        pause(min(0.1, remaining))

def run_controlled(factory, stops, requested, registry, seconds=10, on_connected=None):
    """Close admissions as soon as the shutdown event is observed."""
    class Request:
        def is_set(self):
            observed = requested.is_set()
            if observed:
                registry.begin_shutdown()
            return observed
        def wait(self, interval):
            observed = requested.wait(interval)
            if observed:
                registry.begin_shutdown()
            return observed
    try:
        run_cooperative(factory, stops, Request(), on_connected=on_connected)
    finally:
        drain(registry, seconds)
