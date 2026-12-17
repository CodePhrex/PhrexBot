"""Independent fixed-command client; no general prompting or credential fallback."""
from gateway_auth import credential_digest
from standalone_commands import CommandResult

_ACTIONS = {"verify": "cloud-verify", "result": "cloud-result"}


def unavailable():
    return CommandResult("unavailable", "PHREX | Cloud verification", "warning",
                         "Independent cloud gateway unavailable.")


class CloudClient:
    def __init__(self, port, load, dispatch):
        if type(port) is not int or not 1024 <= port <= 65535 or not callable(load) or not callable(dispatch):
            raise ValueError("Invalid cloud client configuration")
        self._port, self._load, self._dispatch = port, load, dispatch

    def __call__(self, action):
        if type(action) is not str or action not in _ACTIONS:
            return unavailable()
        try:
            secret = self._load()
            credential_digest(secret)
            result = self._dispatch(_ACTIONS[action], self._port, secret)
            return result if type(result) is CommandResult else unavailable()
        except Exception:
            return unavailable()
