"""Host-owned diagnostic snapshot; no transport, credentials or implicit grants."""
from standalone_runtime_diagnostics import FIELDS

def make_snapshot(*, model, cloud_state, sentinel_state, probe):
    """Bind explicit host dependencies; only inventory is actively probed.

    The caller must be the production host. Worker status must come from an
    actual host observation, not configuration or the Windows service state.
    """
    if type(model) is not str or not all(callable(x) for x in (cloud_state, sentinel_state, probe)):
        raise ValueError("Explicit runtime dependencies required")

    def observe(fn, allowed):
        try:
            value = fn()
            return value if type(value) is str and value in allowed else "unknown"
        except Exception:
            return "unknown"

    def snapshot():
        def inventory():
            if not model.strip():
                return "disabled"
            state = probe(model).get("state")
            return {"model_listed": "available", "model_missing": "missing",
                    "disabled": "disabled"}.get(state, "unknown")
        allowed = {key: values for key, _, values in FIELDS}
        return {
            "runtime": "responsive",
            "local_model": observe(inventory, allowed["local_model"]),
            "cloud": observe(cloud_state, allowed["cloud"]),
            "sentinel": observe(sentinel_state, allowed["sentinel"]),
        }
    return snapshot
