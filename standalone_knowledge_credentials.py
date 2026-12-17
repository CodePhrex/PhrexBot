"""Dedicated, expiring console status credential; host explicitly approves its scope."""
import json
import re
import sys
from time import time
from uuid import uuid4

from gateway_auth import Credential, credential_digest, new_credential
from standalone_credentials import _save, _load, _forget
from standalone_identity import Principal, Realm

TARGET = "CodePhrex/PhrexStandalone/KnowledgeStatus/v1"
AUTHORITY = "knowledge-status"

def identity(value):
    if type(value) is not str or not re.fullmatch(r"[A-Z0-9]{1,64}", value):
        raise ValueError("Invalid scope identity")
    return value

def validate(secret):
    credential_digest(secret)
    return secret

def save(secret):
    _save(TARGET, secret, validate, "PHREX knowledge status credential")

def load():
    return _load(TARGET, validate)

def forget():
    return _forget(TARGET)

def issue(team, user, *, deliver=None, clock=time, lifetime=3600):
    team, user = identity(team), identity(user)
    if type(lifetime) is not int or not 1 <= lifetime <= 3600:
        raise ValueError("Invalid knowledge credential lifetime")
    secret = new_credential()
    descriptor = {"version": 1, "digest": credential_digest(secret),
                  "subject": uuid4().hex, "team": team, "user": user,
                  "expires_at": int(clock()) + lifetime}
    (save if deliver is None else deliver)(secret)
    return descriptor

def parse_descriptor(value, *, team, users, administrators, clock=time):
    fields = {"version", "digest", "subject", "team", "user", "expires_at"}
    if type(value) is not dict or set(value) != fields or type(value["version"]) is not int or value["version"] != 1:
        raise ValueError("Invalid knowledge descriptor")
    mapped_team, user = identity(value["team"]), identity(value["user"])
    # Mapping is chosen by the trusted service operator, not by the request.
    if mapped_team != identity(team) or user not in administrators or (user not in users and "*" not in users):
        raise PermissionError("Scope is not an explicitly authorized administrator")
    subject = value["subject"]
    if type(subject) is not str or not re.fullmatch(r"[0-9a-f]{32}", subject):
        raise ValueError("Invalid knowledge credential subject")
    credential = Credential(value["digest"], Principal(Realm.CLIENT, AUTHORITY, subject), value["expires_at"])
    now = clock()
    if not now < credential.expires_at <= now + 3600:
        raise ValueError("Invalid knowledge credential expiry")
    return credential, mapped_team + ":" + user

def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    valid = args == ["forget"] or (len(args) == 3 and args[0] == "provision")
    if not valid or not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Use provision TEAM USER or forget in an interactive Windows console.", file=sys.stderr)
        return 2
    try:
        if args == ["forget"]:
            print("Local knowledge credential removed." if forget() else "No local knowledge credential.")
            return 0
        identity(args[1]); identity(args[2])
        if input("Replace local knowledge-status credential? Type PROVISION: ") != "PROVISION":
            return 1
        print(json.dumps(issue(args[1], args[2]), sort_keys=True))
        print("A trusted service administrator must independently approve the scope and install the digest descriptor. No raw token displayed.")
        return 0
    except (OSError, ValueError, EOFError, KeyboardInterrupt):
        print("Knowledge credential operation failed.", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
