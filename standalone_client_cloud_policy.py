"""Independent client authorization contract for one fixed public cloud probe.

This is not authentication or credential issuance. Only a trusted host that
has authenticated a separately provisioned client may supply this principal
and explicit grant. Existing Slack and diagnostics authorities are excluded.
"""
import re
from standalone_identity import Authorization, Capability, Principal, Realm

AUTHORITY = "cloud-verification"
PROBE_PROMPT = "hello"


def require_client_probe(authorization, principal):
    if (type(authorization) is not Authorization or type(principal) is not Principal
            or principal.realm is not Realm.CLIENT or principal.authority != AUTHORITY
            or not re.fullmatch(r"[0-9a-f]{32}", principal.subject)
            or not authorization.permits(principal, Capability.CLIENT_CLOUD_VERIFY)):
        raise PermissionError("Standalone cloud verification not authorized")
