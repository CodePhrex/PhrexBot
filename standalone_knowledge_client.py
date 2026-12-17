"""Console status client and worker; results never become model context or history."""
from gateway_auth import credential_digest
from standalone_commands import CommandResult
from standalone_knowledge_policy import action

def unavailable():
    return CommandResult("unavailable", "PHREX | Knowledge status", "warning",
                         "Knowledge gateway unavailable; check service configuration and dedicated credential expiry.")

class KnowledgeClient:
    def __init__(self, port, load, dispatch):
        if type(port) is not int or not 1024 <= port <= 65535 or not callable(load) or not callable(dispatch):
            raise ValueError("Invalid knowledge client")
        self._port, self._load, self._dispatch = port, load, dispatch

    def __call__(self, command):
        wire = action(command)
        if wire is None:
            return CommandResult("denied", "PHREX | Knowledge status", "critical", "Only approved read-only status commands are supported.")
        try:
            secret = self._load()
            credential_digest(secret)
            result = self._dispatch(wire, self._port, secret)
            return result if type(result) is CommandResult else unavailable()
        except Exception:
            return unavailable()

def knowledge_worker(command, dispatch, events):
    try:
        result = dispatch(command) if action(command) is not None else unavailable()
        events.put(("knowledge_result", result if type(result) is CommandResult else unavailable()))
    except Exception:
        events.put(("knowledge_result", unavailable()))
