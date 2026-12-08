"""Read-only Windows administrator-managed diagnostic descriptor source.

Deployment must provision the fixed HKLM key with administrator/SYSTEM-only
write access and service-account read access. No client-facing write endpoint.
"""
from threading import Event, Thread
from contextlib import contextmanager
from gateway_protocol import decode

KEY = r"SOFTWARE\CodePhrex\Phrex\RuntimeDiagnostics"
VALUE = "Descriptor"

def read_descriptor():
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, KEY, 0,
                        winreg.KEY_QUERY_VALUE | winreg.KEY_WOW64_64KEY) as key:
        raw, kind = winreg.QueryValueEx(key, VALUE)
    if kind != winreg.REG_SZ or type(raw) is not str or len(raw) > 1024:
        raise ValueError("Invalid protected descriptor")
    return decode(raw.encode("utf-8"), 1024)

def refresh(rotation, reader, previous, audit):
    """Accept only validated changes; failures never extend existing access."""
    try:
        current = reader()
        if current == previous:
            return previous
        rotation.replace(current)
    except Exception:
        audit.warning("Diagnostic renewal rejected or unavailable")
        return previous
    audit.info("Diagnostic credential rotated")
    return current

@contextmanager
def monitor(rotation, initial, audit, *, reader=read_descriptor, interval=10):
    if not 1 <= interval <= 60:
        raise ValueError("Invalid renewal interval")
    stop = Event()
    def run():
        previous = initial
        while not stop.wait(interval):
            previous = refresh(rotation, reader, previous, audit)
    worker = Thread(target=run, name="phrex-diagnostic-renewal", daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=5)
