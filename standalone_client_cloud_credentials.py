"""Separate Windows credential target and typed cloud descriptor.

Issuance is local only; a trusted production administrator must independently
approve and register the descriptor. This module never installs it in a service.
"""
import re
from time import time
from uuid import uuid4
from gateway_auth import Credential, credential_digest, new_credential
from standalone_identity import Principal, Realm
from standalone_client_cloud_policy import AUTHORITY
from standalone_credentials import _save, _load, _forget

TARGET = "CodePhrex/PhrexStandalone/CloudVerification/v1"


def validate(secret):
    credential_digest(secret)
    return secret


def save(secret):
    _save(TARGET, secret, validate, "PHREX independent cloud verification token")


def load():
    return _load(TARGET, validate)


def forget():
    return _forget(TARGET)


def issue(*, deliver=None, clock=time, lifetime=3600):
    if type(lifetime) is not int or not 1 <= lifetime <= 3600:
        raise ValueError("Invalid cloud credential lifetime")
    secret = new_credential()
    descriptor = {"version": 1, "authority": AUTHORITY, "digest": credential_digest(secret),
                  "subject": uuid4().hex, "expires_at": int(clock()) + lifetime}
    (save if deliver is None else deliver)(secret)
    return descriptor


def parse_descriptor(value, *, clock=time):
    if (type(value) is not dict or set(value) != {"version","authority","digest","subject","expires_at"}
            or type(value["version"]) is not int or value["version"] != 1
            or value["authority"] != AUTHORITY):
        raise ValueError("Invalid cloud credential descriptor")
    subject = value["subject"]
    if type(subject) is not str or not re.fullmatch(r"[0-9a-f]{32}", subject):
        raise ValueError("Invalid cloud credential subject")
    credential = Credential(value["digest"], Principal(Realm.CLIENT, AUTHORITY, subject), value["expires_at"])
    now = clock()
    if not now < credential.expires_at <= now + 3600:
        raise ValueError("Invalid cloud credential expiry")
    return credential
