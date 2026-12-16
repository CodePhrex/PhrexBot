"""Read-only Neural Cloud view. Never starts a provider probe or links identities."""
from standalone_runtime_client import read_snapshot

HELP = ("NEURAL CLOUD | COMMANDS",
        "/cloud status — read the authorized production configuration snapshot.",
        "/cloud verify — unavailable without an independent cloud execution grant.",
        "No commands here transmit a prompt or consume provider quota.")


def is_cloud_command(command):
    return command.strip().lower().split()[:1] in (["cloud"], ["/cloud"])


def cloud_action(command):
    parts = command.strip().lower().split()
    if not is_cloud_command(command):
        return None
    if len(parts) == 1 or parts[1:] == ["status"]:
        return "status"
    if parts[1:] in (["verify"], ["providers"], ["quota"], ["help"]):
        return parts[1]
    return "invalid"


def cloud_notice(action, *, connected):
    """Return immediate rows, or None when an authorized snapshot should be read."""
    if action == "status" and connected:
        return None
    title = (("NEURAL CLOUD", "NEURAL CLOUD | DIAGNOSTICS"),)
    if action == "status":
        return title + (("WARNING", "Production diagnostic connection not configured."),
                        ("SYSTEM", "Use explicit --runtime-port and an independent diagnostic credential."))
    if action == "help":
        return (("NEURAL CLOUD", HELP[0]),) + tuple(("SYSTEM", line) for line in HELP[1:])
    if action in ("verify", "providers", "quota"):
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
