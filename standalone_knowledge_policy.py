"""Closed, status-only console command vocabulary. No identity or data access."""
from types import MappingProxyType

COMMANDS = MappingProxyType({
    "memory status": "knowledge-memory-status", "knowledge": "knowledge-memory-status",
    "nexus": "knowledge-nexus-status", "nexus status": "knowledge-nexus-status",
    "learn": "knowledge-learning-status", "learn status": "knowledge-learning-status",
    "brilliance": "knowledge-brilliance-status", "brilliance status": "knowledge-brilliance-status",
})
ACTIONS = frozenset(COMMANDS.values())

def action(command):
    if (type(command) is not str or len(command) > 256
            or any(ord(c) < 32 or ord(c) == 127 for c in command)):
        return None
    return COMMANDS.get(" ".join(command.lower().split()))
