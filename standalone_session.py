"""Ephemeral, catalog-only session gateway. No production configuration or I/O beyond loopback."""
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Thread
from time import time
from uuid import uuid4
from gateway_auth import Credential, CredentialRegistry, credential_digest, new_credential
from gateway_http import create_server
from standalone_identity import Principal, Realm, Capability, Grant, Authorization
from standalone_dispatch import Dispatcher

@dataclass(frozen=True)
class Session:
    port: int
    secret: str = field(repr=False)

@contextmanager
def local_session():
    principal=Principal(Realm.CLIENT,"session-gateway",uuid4().hex)
    secret=new_credential()
    registry=CredentialRegistry([Credential(credential_digest(secret),principal,int(time())+3600)])
    dispatcher=Dispatcher(Authorization([Grant(principal,Capability.CATALOG)]))
    server=create_server(registry,dispatcher)
    worker=Thread(target=server.serve_forever,kwargs={"poll_interval":0.05},daemon=True)
    started=False
    try:
        worker.start()
        started=True
        yield Session(server.server_port,secret)
    finally:
        registry.replace([])
        if started:
            server.shutdown()
            worker.join(timeout=6)
        server.server_close()
