"""Shared process-local admission for diagnostic and ordinary inference."""
from contextlib import contextmanager
from threading import Lock
import psutil

# Conservative cold-load estimates, not measured resident memory requirements.
MODEL_MIN_AVAILABLE = {"mimo-v2.6:latest": 8 * 1024**3, "llama3.2:latest": 3 * 1024**3}

_LOCK = Lock()

class ResourceBusy(RuntimeError):
    pass

@contextmanager
def admission(model=None):
    if not _LOCK.acquire(blocking=False):
        raise ResourceBusy("Local intelligence busy")
    try:
        if psutil.cpu_percent(interval=0.25) >= 95:
            raise ResourceBusy("Local intelligence deferred: CPU pressure")
        memory = psutil.virtual_memory()
        if memory.percent >= 95 or memory.available < 512 * 1024**2:
            raise ResourceBusy("Local intelligence deferred: memory pressure")
        if memory.available < MODEL_MIN_AVAILABLE.get(model, 512 * 1024**2):
            raise ResourceBusy("Local intelligence deferred: model memory budget")
        yield 0 if memory.percent >= 85 else "30s" if memory.percent >= 75 else "5m"
    finally:
        _LOCK.release()
