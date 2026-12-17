"""Internal identity and authorization contract; not an authenticator.

Only a trusted, authenticated transport adapter may create a Principal.
No automatic identity linking, wildcard grants, or Slack role inheritance.
"""
from dataclasses import dataclass
from enum import Enum
import re

class Realm(str, Enum):
    LOCAL = "local"
    SLACK = "slack"
    CLIENT = "client"

class Capability(str, Enum):
    CATALOG = "catalog.read"
    PROJECT = "project.read"
    RUNTIME_DIAGNOSTICS = "runtime.diagnostics.read"
    KNOWLEDGE_STATUS = "knowledge.status.read"
    CLOUD_VERIFY = "cloud.inference.verify"
    CLIENT_CLOUD_VERIFY = "client.cloud.inference.verify"
    HOST_CLOUD_RENEW = "host.cloud.credential.renew"
    HOST_CLOUD_REVOKE = "host.cloud.credential.revoke"

@dataclass(frozen=True)
class Principal:
    realm: Realm
    authority: str
    subject: str

    def __post_init__(self):
        if not isinstance(self.realm,Realm):
            raise ValueError("Unknown identity realm")
        for value in (self.authority,self.subject):
            if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}",value) or value in (".",".."):
                raise ValueError("Invalid identity component")

    @property
    def key(self):
        return (self.realm.value,self.authority,self.subject)

@dataclass(frozen=True)
class Grant:
    principal: Principal
    capability: Capability

    def __post_init__(self):
        if type(self.principal) is not Principal or not isinstance(self.capability,Capability):
            raise ValueError("Invalid grant")

class Authorization:
    def __init__(self, grants=()):
        entries=tuple(grants)
        if len(entries)>1000 or any(type(g) is not Grant for g in entries):
            raise ValueError("Invalid grants")
        self._grants=frozenset((g.principal.key,g.capability) for g in entries)

    def permits(self, principal, capability):
        return (type(principal) is Principal and isinstance(capability,Capability)
                and (principal.key,capability) in self._grants)
