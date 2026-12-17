"""Independent host-owned localhost status transport; disabled unless configured."""
from contextlib import contextmanager
import re
from threading import Thread
from time import time

from gateway_auth import Credential, CredentialRegistry
from gateway_http import create_server
from gateway_protocol import decode
from standalone_dispatch import Dispatcher
from standalone_identity import Authorization, Capability, Grant
from standalone_knowledge_credentials import AUTHORITY, parse_descriptor
from standalone_knowledge_status import make_status

@contextmanager
def knowledge_transport(*, credential, snapshot, port, clock=time):
    if (type(credential) is not Credential or credential.principal.authority != AUTHORITY
            or not clock() < credential.expires_at <= clock() + 3600 or not callable(snapshot)):
        raise ValueError("Explicit knowledge status credential and snapshot required")
    registry = CredentialRegistry([credential], clock=clock)
    auth = Authorization([Grant(credential.principal, Capability.KNOWLEDGE_STATUS)])
    dispatcher = Dispatcher(auth, knowledge_snapshot=snapshot)
    server = create_server(registry, dispatcher, port=port, request_timeout=7)
    worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    started = False
    try:
        worker.start()
        started = True
        yield server.server_port
    finally:
        registry.replace([])
        if started:
            server.shutdown()
            worker.join(timeout=6)
        server.server_close()

def register_knowledge_status(stack, *, env, team, users, administrators, audit, transport=knowledge_transport, clock=time):
    if env.get("PHREX_CONSOLE_KNOWLEDGE_ENABLED") != "true":
        return None
    try:
        raw = env.get("PHREX_CONSOLE_KNOWLEDGE_DESCRIPTOR", "")
        port_text = env.get("PHREX_CONSOLE_KNOWLEDGE_PORT", "")
        if type(raw) is not str or len(raw) > 1024 or not re.fullmatch(r"[0-9]{1,5}", port_text):
            raise ValueError("Invalid knowledge gateway configuration")
        port = int(port_text)
        if not 1024 <= port <= 65535:
            raise ValueError("Invalid knowledge port")
        descriptor = decode(raw.encode("utf-8"), 1024)
        credential, scope = parse_descriptor(descriptor, team=team, users=users, administrators=administrators, clock=clock)
        snapshot = make_status(env.get("PHREX_MEMORY_DB"), scope, env, clock=clock)
        bound = stack.enter_context(transport(credential=credential, snapshot=snapshot, port=port, clock=clock))
    except Exception:
        audit.warning("Console knowledge status transport unavailable")
        return None
    audit.info("Console knowledge status transport registered")
    return bound
