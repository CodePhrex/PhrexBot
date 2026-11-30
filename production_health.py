"""Read-only local telemetry for authorized administrators."""
import os
from pathlib import Path
from runtime_health import inventory_health, inventory_path
from runtime_paths import data_root


def health_report(*, user, team, expected_team, administrators):
    if not user or user == "*" or team != expected_team or not expected_team or user not in administrators:
        raise PermissionError("Administrator access required")
    import psutil
    lines = ["PHREX | SYSTEM HEALTH", "Command handler: responsive", f"Runtime PID: {os.getpid()}"]
    try:
        inventory = inventory_health(inventory_path())
        lines.append("Repository inventory: " + inventory["state"])
    except (OSError, ValueError):
        lines.append("Repository inventory: unknown")
    for label, probe in (("CPU", lambda: psutil.cpu_percent(interval=0.1)),
                         ("Memory", lambda: psutil.virtual_memory().percent),
                         ("Storage", lambda: psutil.disk_usage(str(data_root())).percent)):
        try:
            lines.append(f"{label}: {probe():.1f}%")
        except (OSError, ValueError, psutil.Error):
            lines.append(f"{label}: unknown")
    lines.extend(["Windows service state: not tested", "Slack command delivery: responsive",
                  "GitHub connectivity: not tested", "AI engine connectivity: not tested",
                  "Recovery configuration: not tested"])
    return "\n".join(lines)
