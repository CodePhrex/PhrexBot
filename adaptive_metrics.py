"""Process-local aggregate metrics; never retain question or response text."""
from threading import Lock
from time import monotonic
import sqlite3
from historical_metrics import History, ENGINES
from runtime_paths import data_root

def persist(engine, success, elapsed):
    try:
        History(data_root() / "inference-history.db").record(engine, success, elapsed)
    except (sqlite3.Error, OSError, ValueError, KeyError):
        pass  # Telemetry failure must not mask inference outcomes.

_lock = Lock()
_stats = {name: [0, 0, 0] for name in ENGINES}
_fallbacks = 0

def measure(engine, call):
    start = monotonic()
    success = False
    try:
        from provider_audit import attempt
        result = attempt(engine, call)
        success = True
        return result
    finally:
        elapsed = max(0, int((monotonic()-start)*1000))
        with _lock:
            row = _stats[engine]
            row[0] += 1
            row[1] += int(success)
            row[2] += elapsed
        persist(engine, success, elapsed)

def fallback():
    from provider_audit import emit
    emit("provider_fallback", engine="Neural Cloud")
    global _fallbacks
    with _lock:
        _fallbacks += 1

def lines():
    with _lock:
        result = []
        for name, (count, successes, total) in _stats.items():
            if name not in ("Neural Cloud", "Neural Core", "Neural Lite") and not count:
                continue
            result.append(f"AI {name}: {successes}/{count} completed; mean attempt {total//count}ms" if count else f"AI {name}: not tested")
        result.append(f"AI cloud fallbacks: {_fallbacks}")
        return result
