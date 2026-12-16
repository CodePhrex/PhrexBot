"""Explicit standalone cloud-verification loopback transport, not service registration."""
from contextlib import contextmanager, nullcontext
from threading import Thread
from time import time, monotonic
from gateway_auth import Credential
from gateway_http import create_server
from standalone_identity import Authorization, Grant, Capability
from standalone_client_cloud_policy import require_client_probe
from standalone_client_cloud_job import CloudJob
from standalone_client_cloud_rotation import CloudRotation
from standalone_client_cloud_lifecycle import monitor_expiry
from standalone_dispatch import Dispatcher


@contextmanager
def cloud_transport(*, credential, verifier, port=0, clock=time, monotonic_clock=monotonic, lifecycle_audit=None):
    """Accept a separately provisioned host credential, not raw user-supplied identities."""
    from standalone_cloud_verification import CloudVerifier
    if type(credential) is not Credential or type(verifier) is not CloudVerifier:
        raise ValueError("Explicit cloud credential and verifier required")
    now = clock()
    if not now < credential.expires_at <= now + 3600:
        raise ValueError("Cloud credential must expire within one hour")
    auth = Authorization([Grant(credential.principal, Capability.CLIENT_CLOUD_VERIFY)])
    require_client_probe(auth, credential.principal)
    # Static lifecycle only: no replacement handle exposed to callers or service configuration.
    rotation = CloudRotation(credential, clock=clock, monotonic_clock=monotonic_clock)
    registry = rotation.registry
    job = CloudJob(auth, credential.principal, verifier.verify_client,
                   current=rotation.is_current, clock=monotonic_clock)
    dispatcher = Dispatcher(auth, cloud_job=job)
    server = create_server(registry, dispatcher, port=port, request_timeout=7, cloud_rotation=rotation)
    worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    started = False
    try:
        worker.start()
        started = True
        with (monitor_expiry(rotation, lifecycle_audit) if lifecycle_audit is not None else nullcontext()):
            yield server.server_port
    finally:
        rotation.close()
        job.close()
        if started:
            server.shutdown()
            worker.join(timeout=6)
        server.server_close()
