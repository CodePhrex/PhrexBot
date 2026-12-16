"""Read-only host lifecycle observation; never renews or issues credentials."""
from contextlib import contextmanager
from threading import Event, Thread


def report_transition(rotation, previous, audit):
    """Emit bounded state transitions without credential identifiers or values."""
    state = rotation.status().state
    if state != previous:
        if state in ("expiring", "expired", "revoked"):
            audit.warning("Standalone cloud credential lifecycle: " + state)
        elif state == "active":
            audit.info("Standalone cloud credential lifecycle: active")
    return state


@contextmanager
def monitor_expiry(rotation, audit, *, interval=10):
    if type(interval) is not int or not 1 <= interval <= 60:
        raise ValueError("Invalid cloud credential monitor interval")
    stop = Event()
    def run():
        previous = report_transition(rotation, None, audit)
        while not stop.wait(interval):
            previous = report_transition(rotation, previous, audit)
    worker = Thread(target=run, name="phrex-cloud-expiry", daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=5)
