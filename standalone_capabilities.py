"""Closed capability registry for the initial standalone command surface.

Recognition does not grant permission or imply a configured runtime.
"""
from dataclasses import dataclass
from types import MappingProxyType
from standalone_identity import Capability
from standalone_knowledge_policy import ACTIONS as KNOWLEDGE_ACTIONS

@dataclass(frozen=True)
class CommandSpec:
    action: str
    capability: Capability
    connected: bool
    max_arguments: int

def spec(action,capability,connected=False,max_arguments=0):
    return CommandSpec(action,capability,connected,max_arguments)

COMMANDS=MappingProxyType({
    "help":spec("help",Capability.CATALOG),
    "capabilities":spec("capabilities",Capability.CATALOG),
    "runtime-health":spec("runtime-health",Capability.RUNTIME_DIAGNOSTICS),
    "cloud-verify":spec("cloud-verify",Capability.CLIENT_CLOUD_VERIFY),
    "cloud-result":spec("cloud-result",Capability.CLIENT_CLOUD_VERIFY),
    **{name:spec(name,Capability.PROJECT,True,1) for name in
       ("status","builds","progress","digest","alerts","approvals","security")},
})

KNOWLEDGE_COMMANDS=MappingProxyType({name:spec(name,Capability.KNOWLEDGE_STATUS) for name in sorted(KNOWLEDGE_ACTIONS)})

def resolve(command, *, knowledge=False):
    """Return canonical spec and arguments, or None for unsupported syntax."""
    if not isinstance(command,str) or len(command)>256 or any(ord(c)<32 or ord(c)==127 for c in command):
        return None
    parts=command.strip().split() or ["help"]
    action=parts[0].lower()
    entry=COMMANDS.get(action)
    if entry is None and knowledge is True:
        entry=KNOWLEDGE_COMMANDS.get(action)
    if entry is None or len(parts)-1>entry.max_arguments:
        return None
    if len(parts)>1:
        import re
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",parts[1]) or parts[1] in (".",".."):
            return None
    return entry,tuple(p.lower() for p in parts[1:])

def available(authorization,principal,*,connected=False,knowledge=False):
    """Only authorized and mode-compatible entries; no provider readiness claim."""
    if type(connected) is not bool or type(knowledge) is not bool:
        raise ValueError("Invalid runtime mode")
    entries=tuple(COMMANDS.values())+(tuple(KNOWLEDGE_COMMANDS.values()) if knowledge else ())
    return tuple(entry for entry in entries
                 if (connected or not entry.connected)
                 and authorization.permits(principal,entry.capability))
