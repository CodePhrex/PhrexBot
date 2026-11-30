"""Process-local aggregate metrics; never retain question or response text."""
from threading import Lock
from time import monotonic

_lock = Lock()
_stats = {name: [0, 0, 0] for name in ("Neural Cloud", "Neural Core")}
_fallbacks = 0

def measure(engine, call):
    start = monotonic()
    success = False
    try:
        result = call()
        success = True
        return result
    finally:
        elapsed = max(0, int((monotonic()-start)*1000))
        with _lock:
            row = _stats[engine]
            row[0] += 1
            row[1] += int(success)
            row[2] += elapsed

def fallback():
    global _fallbacks
    with _lock:
        _fallbacks += 1

def lines():
    with _lock:
        result = []
        for name, (count, successes, total) in _stats.items():
            result.append(f"AI {name}: {successes}/{count} completed; mean attempt {total//count}ms" if count else f"AI {name}: not tested")
        result.append(f"AI cloud fallbacks: {_fallbacks}")
        return result
