"""Read-only local telemetry for authorized administrators."""
import os
import time
from runtime_health import inventory_health, inventory_path
from runtime_paths import data_root
from ollama_readiness import readiness


def windows_service_lines():
    import psutil
    try:
        service = psutil.win_service_get("PhrexIntelligence").as_dict()
        status = service.get("status")
        mode = service.get("start_type")
        status = status if status in {"running", "stopped", "paused", "start_pending", "stop_pending", "continue_pending", "pause_pending"} else "unknown"
        mode = mode if mode in {"automatic", "manual", "disabled"} else "unknown"
        return [f"Windows service state: {status}", f"Windows service startup: {mode}"]
    except (AttributeError, OSError, psutil.Error):
        return ["Windows service state: unknown", "Windows service startup: unknown"]


def ai_engine_lines():
    start = time.monotonic()
    result = readiness(os.getenv("PHREX_OLLAMA_MODEL", "").strip())
    elapsed = max(0, int((time.monotonic() - start) * 1000))
    state = result.get("state")
    connectivity = {"disabled": "disabled", "model_listed": "responsive", "model_missing": "responsive", "invalid_response": "invalid response", "unavailable": "unavailable"}.get(state, "unknown")
    model = {"model_listed": "available", "model_missing": "missing", "disabled": "disabled"}.get(state, "unknown")
    lines = [f"AI engine connectivity: {connectivity}", f"AI model availability: {model}", "AI inference: not tested"]
    if state != "disabled":
        lines.append(f"AI readiness probe duration: {elapsed}ms")
    return lines


def health_report(*, user, team, expected_team, administrators):
    if not user or user == "*" or team != expected_team or not expected_team or user not in administrators:
        raise PermissionError("Administrator access required")
    import psutil
    lines = ["PHREX | SYSTEM HEALTH", "Command handler: responsive", f"Runtime PID: {os.getpid()}"]
    try:
        inventory = inventory_health(inventory_path())
        lines.append("Repository inventory: " + inventory["state"])
    except (OSError, ValueError, KeyError):
        lines.append("Repository inventory: unknown")
    for label, probe in (("CPU", lambda: psutil.cpu_percent(interval=0.1)),
                         ("Memory", lambda: psutil.virtual_memory().percent),
                         ("Storage", lambda: psutil.disk_usage(str(data_root())).percent)):
        try:
            lines.append(f"{label}: {probe():.1f}%")
        except (OSError, ValueError, KeyError, psutil.Error):
            lines.append(f"{label}: unknown")
    try:
        uptime = max(0, int(time.time() - psutil.Process().create_time()))
        lines.append(f"Runtime uptime: {uptime}s")
    except (OSError, ValueError, psutil.Error):
        lines.append("Runtime uptime: unknown")
    lines.extend(windows_service_lines())
    lines.extend(["Slack command delivery: responsive",
                  "GitHub connectivity: not tested",
                  "Recovery configuration: not tested"])
    lines.extend(ai_engine_lines())
    return "\n".join(lines)
