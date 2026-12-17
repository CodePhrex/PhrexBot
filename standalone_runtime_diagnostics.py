"""Allowlisted production snapshot contract; no credentials or private text.

A trusted production host must supply the snapshot callable and an independent
RUNTIME_DIAGNOSTICS grant. This module does not discover or start that host.
"""
from standalone_commands import CommandResult

FIELDS = (
    ("runtime", "Production runtime", frozenset(("responsive", "degraded", "unknown"))),
    ("local_model", "Neural Core inventory", frozenset(("available", "missing", "disabled", "unknown"))),
    ("cloud", "Neural Cloud configuration", frozenset(("configured", "disabled", "unknown"))),
    ("sentinel", "Sentinel worker", frozenset(("running", "stopped", "disabled", "unknown"))),
)

def runtime_health(snapshot, *, remaining=None):
    unavailable = CommandResult("unavailable", "PHREX | Runtime diagnostics", "warning",
                                "Authorized production snapshot unavailable.")
    if snapshot is None:
        return unavailable
    try:
        raw = snapshot()
        if type(raw) is not dict or set(raw) != {key for key, _, _ in FIELDS}:
            return unavailable
        if any(type(raw[key]) is not str or raw[key] not in allowed for key, _, allowed in FIELDS):
            return unavailable
    except Exception:
        return unavailable
    lines = [label + ": " + raw[key] for key, label, _ in FIELDS]
    if remaining is not None:
        try:
            seconds=remaining()
            if type(seconds) is not int or not 0 <= seconds <= 3600:
                raise ValueError("Invalid expiry telemetry")
            lines.append(f"Credential remaining at snapshot: {seconds}s")
        except Exception:
            lines.append("Credential remaining at snapshot: unknown")
    lines.append("Snapshot only; inference and end-to-end readiness not established.")
    return CommandResult("ok", "PHREX | Runtime diagnostics", "neutral", "\n".join(lines))
