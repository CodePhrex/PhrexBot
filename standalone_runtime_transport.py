"""Opt-in, host-owned loopback diagnostics transport with independent credentials."""
from contextlib import contextmanager
from threading import Thread
from time import time
from gateway_auth import Credential, CredentialRegistry
from gateway_http import create_server
from standalone_identity import Authorization, Capability, Grant, Principal
from standalone_dispatch import Dispatcher

@contextmanager
def diagnostic_transport(*, credential, snapshot, port=0, clock=time):
    """The trusted host provisions the digest and expiry; never accepts raw secrets."""
    if type(credential) is not Credential or not callable(snapshot):
        raise ValueError("Explicit diagnostic credential and snapshot required")
    now=clock()
    if not now < credential.expires_at <= now+3600:
        raise ValueError("Diagnostic credential must expire within one hour")
    registry=CredentialRegistry([credential], clock=clock)
    authorization=Authorization([Grant(credential.principal, Capability.RUNTIME_DIAGNOSTICS)])
    dispatcher=Dispatcher(authorization, runtime_snapshot=snapshot)
    server=create_server(registry, dispatcher, port=port, request_timeout=7)
    worker=Thread(target=server.serve_forever, kwargs={"poll_interval":0.05}, daemon=True)
    started=False
    try:
        worker.start()
        started=True
        yield server.server_port
    finally:
        registry.replace([])
        if started:
            server.shutdown()
            worker.join(timeout=6)
        server.server_close()
