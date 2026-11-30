"""Read-only local telemetry for authorized administrators."""
import os
import time
import requests
import subprocess
from runtime_health import inventory_health, inventory_path
from runtime_paths import data_root
from ollama_readiness import readiness
from inference_health import latest_observation
from adaptive_metrics import lines as adaptive_lines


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
    configured_model = os.getenv("PHREX_OLLAMA_MODEL", "").strip()
    result = readiness(configured_model)
    elapsed = max(0, int((time.monotonic() - start) * 1000))
    state = result.get("state")
    connectivity = {"disabled": "disabled", "model_listed": "responsive", "model_missing": "responsive", "invalid_response": "invalid response", "unavailable": "unavailable"}.get(state, "unknown")
    model = {"model_listed": "available", "model_missing": "missing", "disabled": "disabled"}.get(state, "unknown")
    lines = [f"AI engine connectivity: {connectivity}", f"AI model availability: {model}", latest_observation(configured_model)]
    if state != "disabled":
        lines.append(f"AI readiness probe duration: {elapsed}ms")
    cloud = os.getenv("PHREX_CLOUD_ENABLED") == "true"
    model = os.getenv("PHREX_CLOUD_MODEL", "").strip()
    lines.append("AI cloud configuration: " + ("disabled" if not cloud else "configured; live readiness unverified" if model.lower().endswith(":cloud") else "invalid or missing model"))
    lines.extend(adaptive_lines())
    return lines


def github_health_lines():
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        return ["GitHub connectivity: not configured"]
    start = time.monotonic()
    try:
        response = requests.get("https://api.github.com/rate_limit", headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}, timeout=(2, 3), allow_redirects=False)
        if response.status_code != 200:
            return ["GitHub connectivity: HTTP " + str(response.status_code)]
        core = response.json()["resources"]["core"]
        remaining, limit = core["remaining"], core["limit"]
        if type(remaining) is not int or type(limit) is not int or not 0 <= remaining <= limit:
            raise ValueError("Invalid quota")
        return ["GitHub connectivity: responsive", f"GitHub core quota: {remaining}/{limit}", f"GitHub probe duration: {int((time.monotonic()-start)*1000)}ms"]
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return ["GitHub connectivity: unknown"]


def parse_recovery(output):
    import re
    if not re.search(r"^SERVICE_NAME:[ \t]*PhrexIntelligence[ \t]*$", output, re.MULTILINE):
        return "unknown"
    match = re.search(r"^[ \t]*FAILURE_ACTIONS[ \t]*:[ \t]*(.*)$", output, re.MULTILINE)
    if not match:
        if all(re.search(r"^[ \t]*" + label + r"[ \t]*:", output, re.MULTILINE) for label in (r"RESET_PERIOD \(in seconds\)", "REBOOT_MESSAGE", "COMMAND_LINE")):
            return "not configured"
        return "unknown"
    actions = [match.group(1)] + output[match.end():].splitlines()
    actions = [line.strip() for line in actions if line.strip()]
    if not actions or any(not re.match(r"^(RESTART|NONE|REBOOT|RUN PROCESS)\b", line) for line in actions):
        return "unknown"
    return "restart configured" if any(line.startswith("RESTART") for line in actions) else "no restart configured"


def recovery_lines():
    if os.name != "nt":
        return ["Recovery configuration: unknown"]
    try:
        # Fixed system executable and service name; no shell or configuration changes.
        executable = os.path.join(os.environ["SystemRoot"], "System32", "sc.exe")
        result = subprocess.run([executable, "qfailure", "PhrexIntelligence"], capture_output=True, text=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode != 0:
            return ["Recovery configuration: unknown"]
        return ["Recovery configuration: " + parse_recovery(result.stdout)]
    except (OSError, KeyError, ValueError, subprocess.SubprocessError):
        return ["Recovery configuration: unknown"]


def health_classification(lines):
    if "Windows service state: stopped" in lines:
        return "critical"
    if any(line.startswith(("GitHub connectivity: HTTP ", "AI engine connectivity: unavailable", "AI model availability: missing")) for line in lines):
        return "degraded; acceptance incomplete"
    if any(line.startswith("Resource warning:") for line in lines):
        return "degraded; resource pressure; acceptance incomplete"
    # A command response cannot prove database integrity, inference or recovery behavior.
    return "partially verified; acceptance incomplete"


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
            value = probe()
            lines.append(f"{label}: {value:.1f}%")
            if value >= 95 or (label == "Memory" and value >= 90):
                lines.append(f"Resource warning: {label} utilization high")
        except (OSError, ValueError, KeyError, psutil.Error):
            lines.append(f"{label}: unknown")
    try:
        uptime = max(0, int(time.time() - psutil.Process().create_time()))
        lines.append(f"Runtime uptime: {uptime//3600}h {(uptime%3600)//60}m {uptime%60}s")
    except (OSError, ValueError, psutil.Error):
        lines.append("Runtime uptime: unknown")
    lines.extend(windows_service_lines())
    lines.append("Slack command delivery: responsive")
    lines.extend(recovery_lines())
    lines.extend(github_health_lines())
    lines.extend(ai_engine_lines())
    lines.insert(1, "Overall health: " + health_classification(lines))
    return "\n".join(lines)
