"""Explicitly invoked benchmark harness; no provider activation or scheduling."""
from time import monotonic
from statistics import median

PROMPTS = ("what is gravity", "what is quantum computing", "explain calculus",
           "what is photosynthesis", "what is machine learning")

def benchmark(engines, *, approved=False, clock=monotonic):
    """Engines are caller-supplied authorized callables; results omit answer text."""
    if approved is not True:
        raise PermissionError("Benchmark approval required")
    if not 1 <= len(engines) <= 3:
        raise ValueError("Expected one to three engines")
    results = {}
    for label, answer in engines.items():
        samples = []
        for prompt in PROMPTS:
            start = clock()
            try:
                value = answer(prompt)
                success = isinstance(value, str) and bool(value.strip())
            except (RuntimeError, TimeoutError):
                success = False
            elapsed = max(0, round((clock()-start)*1000))
            samples.append({"elapsed_ms": elapsed, "success": success})
        successful = [s["elapsed_ms"] for s in samples if s["success"]]
        results[label] = {"attempts": len(samples), "successes": len(successful),
                          "median_success_ms": median(successful) if successful else None,
                          "samples": samples}
    return results
