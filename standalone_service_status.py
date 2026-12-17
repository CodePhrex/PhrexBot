"""Read-only Windows service status using the caller's OS access.
Never reads production config, secrets, private telemetry, or Slack identity.
"""
import os
from standalone_commands import CommandResult

STATES=frozenset(("running","stopped","paused","start_pending","stop_pending",
                  "continue_pending","pause_pending"))
MODES=frozenset(("automatic","manual","disabled"))

def service_status(query=None):
    try:
        if query is None:
            if os.name!="nt":
                raise OSError("Windows required")
            import psutil
            query=lambda: psutil.win_service_get("PhrexIntelligence").as_dict()
        info=query()
        state=info.get("status")
        mode=info.get("start_type")
        if state not in STATES: state="unknown"
        if mode not in MODES: mode="unknown"
    except Exception:
        state=mode="unknown"
    return CommandResult("ok" if state!="unknown" else "unavailable",
        "PHREX | Local service status",
        "operational" if state=="running" else "warning",
        f"Windows service state: {state}\nWindows service startup: {mode}\n"
        "OS-visible status only; no production administrator access or inference readiness claim.")
