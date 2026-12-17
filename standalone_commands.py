"""Internal, transport-neutral, read-only command contract (PS-01A).

Not an authentication boundary. No privileged commands or external I/O.
"""
from dataclasses import dataclass
from command_reference import GROUPS

@dataclass(frozen=True)
class CommandResult:
    status: str
    title: str
    tone: str
    text: str

def dispatch_local(command: str) -> CommandResult:
    """Initial standalone catalog; no credentials, providers or persistence."""
    if not isinstance(command,str) or len(command)>256 or any(ord(c)<32 or ord(c)==127 for c in command):
        return CommandResult("invalid","Invalid command","warning","Use a supported local command.")
    action=command.strip().lower()
    if action in ("","help"):
        return CommandResult("ok","PHREX | Standalone Command Center","neutral",
            "Available local commands:\nhelp — Show this guide.\ncapabilities — Show current standalone capabilities.\n"
            "Other Phrex commands are not enabled through this boundary.")
    if action=="capabilities":
        return CommandResult("ok","PHREX | Standalone capabilities","operational",
            f"Reference catalog: {sum(len(rows) for _,rows in GROUPS)} entries.\n"
            "Standalone commands: help, capabilities.\n"
            "Gateway, inference, memory and project operations: not enabled.\n"
            "Provider readiness: untested.")
    return CommandResult("unavailable","Command unavailable","warning",
        "This command is not enabled in the standalone runtime.")
