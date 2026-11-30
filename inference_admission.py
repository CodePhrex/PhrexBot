"""Shared process-local admission for diagnostic and ordinary inference."""
from contextlib import contextmanager
from threading import Lock
import psutil

_LOCK = Lock()

class ResourceBusy(RuntimeError):
    pass

@contextmanager
def admission():
    if not _LOCK.acquire(blocking=False):
        raise ResourceBusy("Local intelligence busy")
    try:
        if psutil.cpu_percent(interval=0.25) >= 95:
            raise ResourceBusy("Local intelligence deferred: CPU pressure")
        memory = psutil.virtual_memory()
        if memory.percent >= 95 or memory.available < 512 * 1024**2:
            raise ResourceBusy("Local intelligence deferred: memory pressure")
        yield 0 if memory.percent >= 85 else "30s" if memory.percent >= 75 else "5m"
    finally:
        _LOCK.release()
