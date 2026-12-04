"""Cooperative shutdown contract, independent of Windows signaling transport."""
from threading import Event

def run_cooperative(factory, stops, requested, poll_seconds=0.25, on_connected=None):
    """Connect without blocking forever in the SDK start method."""
    if not 0 < poll_seconds <= 1:
        raise ValueError("invalid polling interval")
    handler = None
    try:
        if requested.is_set():
            return
        handler = factory()
        handler.connect()
        if on_connected is not None and not requested.is_set():
            on_connected()
        while not requested.wait(poll_seconds):
            pass
    finally:
        for stop in stops:
            stop.set()
        if handler is not None:
            handler.close()

def new_request():
    return Event()
