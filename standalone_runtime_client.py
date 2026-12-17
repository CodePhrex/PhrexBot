"""Standalone read-only production client; independent credentials, no context."""
from standalone_commands import CommandResult
from gateway_auth import credential_digest

def unavailable():
    return CommandResult("unavailable","PHREX | Runtime diagnostics","warning",
                         "Production diagnostic connection unavailable; check configuration and credential expiry.")

class RuntimeClient:
    def __init__(self,port,load,dispatch):
        if type(port) is not int or not 1024<=port<=65535 or not callable(load) or not callable(dispatch):
            raise ValueError("Invalid diagnostic client")
        self._port=port
        self._load=load
        self._dispatch=dispatch

    def __call__(self):
        try:
            secret=self._load()
            credential_digest(secret)
            return self._dispatch("runtime-health",self._port,secret)
        except Exception:
            return unavailable()

def read_snapshot(client):
    try:
        result=client()
        if type(result) is not CommandResult:
            return unavailable()
        return result
    except Exception:
        return unavailable()
