"""Explicit, separate production diagnostic credential provisioning.

Only the digest descriptor is returned to the provisioning operator. The raw
secret is delivered to the current Windows user's dedicated credential target.
The descriptor still requires a trusted production administrator to install it.
"""
import json
import sys
from time import time
from uuid import uuid4
from gateway_auth import Credential, credential_digest, new_credential
from standalone_identity import Principal, Realm
from standalone_credentials import _save, _load, _forget

TARGET = "CodePhrex/PhrexStandalone/RuntimeDiagnostics/v1"
AUTHORITY = "runtime-diagnostics"

def validate(secret):
    credential_digest(secret)
    return secret

def save(secret):
    _save(TARGET, secret, validate, "PHREX runtime diagnostics token")

def load():
    return _load(TARGET, validate)

def forget():
    return _forget(TARGET)

def issue(*, deliver=None, clock=time, lifetime=3600):
    if type(lifetime) is not int or not 1 <= lifetime <= 3600:
        raise ValueError("Invalid diagnostic credential lifetime")
    secret = new_credential()
    descriptor = {"version": 1, "digest": credential_digest(secret),
                  "subject": uuid4().hex, "expires_at": int(clock()) + lifetime}
    (save if deliver is None else deliver)(secret)
    return descriptor

def parse_descriptor(value, *, clock=time):
    if type(value) is not dict or set(value) != {"version","digest","subject","expires_at"}:
        raise ValueError("Invalid diagnostic descriptor")
    if type(value["version"]) is not int or value["version"] != 1:
        raise ValueError("Invalid diagnostic descriptor version")
    subject = value["subject"]
    import re
    if type(subject) is not str or not re.fullmatch(r"[0-9a-f]{32}", subject):
        raise ValueError("Invalid diagnostic subject")
    credential = Credential(value["digest"], Principal(Realm.CLIENT, AUTHORITY, subject), value["expires_at"])
    now = clock()
    if not now < credential.expires_at <= now + 3600:
        raise ValueError("Invalid diagnostic credential expiry")
    return credential

def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args not in (["provision"], ["forget"]) or not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Use provision or forget in an interactive Windows console.", file=sys.stderr)
        return 2
    try:
        if args == ["forget"]:
            print("Local diagnostic credential removed." if forget() else "No local diagnostic credential.")
            return 0
        if input("Replace the local diagnostic credential? Type PROVISION: ") != "PROVISION":
            return 1
        print(json.dumps(issue(), sort_keys=True))
        print("Install the digest descriptor through an authorized production administrator. No raw token displayed.")
        return 0
    except (OSError, ValueError, EOFError, KeyboardInterrupt):
        print("Diagnostic credential operation failed.", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
