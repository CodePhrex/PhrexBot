"""Ephemeral standalone session; explicit opt-in for project reads."""
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Thread
from time import time
from uuid import uuid4
from gateway_auth import Credential, CredentialRegistry, credential_digest, new_credential
from gateway_http import create_server
from standalone_identity import Principal, Realm, Capability, Grant, Authorization
from standalone_dispatch import Dispatcher
from standalone_project_transport import make_fetch
from ci_sentinel import REPOSITORIES
import re

@dataclass(frozen=True)
class Session:
    port: int
    secret: str = field(repr=False)

def project_inventory(names):
    allowed={r.split("/")[1].lower():r for r in REPOSITORIES}
    if not names or len(names)>6 or len(set(names))!=len(names) or any(n not in allowed for n in names):
        raise ValueError("Select distinct approved project names")
    return {name:allowed[name] for name in names}

@contextmanager
def local_session(*, projects=(), github_token=None):
    if projects:
        repos=project_inventory(projects)
        if type(github_token) is not str or not re.fullmatch(r"github_pat_[A-Za-z0-9_]{20,500}",github_token):
            raise ValueError("An independently provisioned fine-grained GitHub token is required")
        fetch=make_fetch(repos)
    elif github_token is not None:
        raise ValueError("Credential requires explicit project selection")
    principal=Principal(Realm.CLIENT,"session-gateway",uuid4().hex)
    secret=new_credential()
    registry=CredentialRegistry([Credential(credential_digest(secret),principal,int(time())+3600)])
    grants=[Grant(principal,Capability.CATALOG)]
    if projects:
        grants.append(Grant(principal,Capability.PROJECT))
        dispatcher=Dispatcher(Authorization(grants),connected=True,repos=repos,token=github_token,fetch=fetch)
    else:
        dispatcher=Dispatcher(Authorization(grants))
    server=create_server(registry,dispatcher,request_timeout=7 if projects else 5)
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
