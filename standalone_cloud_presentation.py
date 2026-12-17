"""Unsaved Neural Cloud views; status and explicit independent verification."""
import re
from standalone_client_cloud_client import unavailable
from standalone_runtime_client import read_snapshot

HELP = ("NEURAL CLOUD | COMMANDS",
        "/cloud status — read the authorized production configuration snapshot.",
        "/cloud verify — request one fixed cloud probe; may consume provider quota.",
        "/cloud result — read the latest authorized probe observation.",
        "Verification requires a separate --cloud-port and cloud credential; no private prompt sent.")


def is_cloud_command(command):
    return command.strip().lower().split()[:1] in (["cloud"], ["/cloud"])


def cloud_action(command):
    parts = command.strip().lower().split()
    if not is_cloud_command(command):
        return None
    if len(parts) == 1 or parts[1:] == ["status"]:
        return "status"
    if parts[1:] in (["verify"], ["result"], ["providers"], ["quota"], ["help"]):
        return parts[1]
    return "invalid"


def cloud_notice(action, *, connected, verification_connected=False):
    """Return immediate rows, or None when an authorized snapshot should be read."""
    if action == "status" and connected:
        return None
    if action in ("verify", "result") and verification_connected:
        return None
    title = (("NEURAL CLOUD", "NEURAL CLOUD | DIAGNOSTICS"),)
    if action == "status":
        return title + (("WARNING", "Production diagnostic connection not configured."),
                        ("SYSTEM", "Use explicit --runtime-port and an independent diagnostic credential."))
    if action == "help":
        return (("NEURAL CLOUD", HELP[0]),) + tuple(("SYSTEM", line) for line in HELP[1:])
    if action in ("verify", "result"):
        return title + (("WARNING", "Independent cloud verification connection not configured."),
                        ("SYSTEM", "Requires a separate --cloud-port and cloud credential."))
    if action in ("providers", "quota"):
        return title + (("WARNING", "Operation unavailable in standalone diagnostics."),
                        ("SYSTEM", "A separately authorized cloud interface is required."))
    return title + (("WARNING", "Unsupported cloud command. Use /cloud help."),)


def cloud_status_rows(result):
    title = (("NEURAL CLOUD", "NEURAL CLOUD | STATUS"),)
    state = None
    if result.status == "ok":
        prefix = "Neural Cloud configuration: "
        values = [line[len(prefix):] for line in result.text.splitlines() if line.startswith(prefix)]
        if len(values) == 1 and values[0] in ("configured", "disabled", "unknown"):
            state = values[0]
    if state is None:
        rows = (("WARNING", "│ Configuration: unavailable"),)
    else:
        rows = (({"configured": "NEURAL CLOUD", "disabled": "SYSTEM", "unknown": "WARNING"}[state],
                 "│ Configuration: " + state),)
    return title + rows + (
        ("WARNING", "│ Cloud inference: not verified by this snapshot"),
        ("SYSTEM", "│ Observed inference latency: unavailable"),
        ("SYSTEM", "Read-only snapshot; no cloud provider contacted by this command."),
        ("TELEMETRY", "Session only; not saved or sent to the model."),
    )


def cloud_snapshot_worker(client, events):
    events.put(("cloud_result", read_snapshot(client)))


_STATES = {"inference verified", "inference unverified", "not configured", "busy", "not run", "running", "cooldown"}
_PROVIDERS = {"Groq", "Gemini", "OpenRouter", "Cerebras", "unavailable"}


def cloud_verification_rows(result):
    title = (("NEURAL CLOUD", "NEURAL CLOUD | VERIFICATION"),)
    prefix = ("Cloud verification: ", "Provider: ", "Observation elapsed: ")
    if result.status != "ok" or type(result.text) is not str:
        return title + (("WARNING", "│ Authorized cloud observation unavailable."),)
    lines = result.text.splitlines()
    if len(lines) != 3 or not all(line.startswith(p) for line,p in zip(lines,prefix)):
        return title + (("WARNING", "│ Invalid cloud observation."),)
    state, provider, elapsed = (line[len(p):] for line,p in zip(lines,prefix))
    measured = re.fullmatch(r"(0|[1-9][0-9]{0,7})ms", elapsed)
    ms = int(measured[1]) if measured else None
    if (state not in _STATES or provider not in _PROVIDERS
            or (elapsed != "unavailable" and (ms is None or ms > 86400000))
            or (state == "inference verified" and (provider == "unavailable" or ms is None or ms > 45000))
            or (state not in ("inference verified","inference unverified")
                and (provider != "unavailable" or elapsed != "unavailable"))):
        return title + (("WARNING", "│ Invalid cloud observation."),)
    role = "SUCCESS" if state == "inference verified" else ("PROCESSING" if state == "running" else "WARNING")
    rows = title + ((role, "│ Cloud verification: " + state),
                    ("SYSTEM", "│ Provider: " + provider),
                    ("TELEMETRY", "│ Observation elapsed: " + elapsed))
    if state == "running":
        rows += (("SYSTEM", "Retrieve with /cloud result; completion not confirmed."),)
    elif state == "cooldown":
        rows += (("SYSTEM", "Start cooldown active. Use /cloud result for the latest observation."),)
    return rows + (("SYSTEM", "One configured provider only; not end-to-end readiness."),
                   ("TELEMETRY", "Session only; not saved or sent to the model."))


def cloud_verification_worker(client, action, events):
    from standalone_commands import CommandResult
    try:
        result = client(action)
        if type(result) is not CommandResult:
            result = unavailable()
    except Exception:
        result = unavailable()
    events.put(("cloud_verification_result", result))
