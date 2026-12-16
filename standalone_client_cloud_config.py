"""Static cloud configuration validation shared by preflight and registration.

No network, credential issuance, storage access, provider probing or service changes.
"""
import re
from dataclasses import dataclass, field
from time import time
from gateway_protocol import decode
from gateway_auth import Credential
from standalone_client_cloud_credentials import parse_descriptor


@dataclass(frozen=True)
class CloudConfiguration:
    port: int
    credential: Credential = field(repr=False)


def parse_cloud_configuration(env, *, clock=None):
    if env.get("PHREX_STANDALONE_CLOUD_ENABLED") != "true":
        return None
    if env.get("PHREX_CLOUD_ENABLED") != "true":
        raise ValueError("Cloud provider not explicitly enabled")
    raw = env.get("PHREX_STANDALONE_CLOUD_DESCRIPTOR", "")
    port_text = env.get("PHREX_STANDALONE_CLOUD_PORT", "")
    if (type(raw) is not str or not 1 <= len(raw) <= 1024
            or type(port_text) is not str or not re.fullmatch(r"[0-9]{1,5}", port_text)):
        raise ValueError("Invalid standalone cloud configuration")
    port = int(port_text)
    if not 1024 <= port <= 65535:
        raise ValueError("Invalid standalone cloud port")
    if env.get("PHREX_RUNTIME_DIAGNOSTICS_ENABLED") == "true":
        diag_port = env.get("PHREX_RUNTIME_DIAGNOSTICS_PORT", "")
        if type(diag_port) is str and re.fullmatch(r"[0-9]{1,5}", diag_port) and int(diag_port) == port:
            raise ValueError("Cloud and diagnostics ports must differ")
    options = {} if clock is None else {"clock": clock}
    credential = parse_descriptor(decode(raw.encode("utf-8"), 1024), **options)
    # Also reject accidental reuse of a static diagnostic digest when present.
    # Registry-backed credentials remain administered separately.
    if env.get("PHREX_RUNTIME_DIAGNOSTICS_ENABLED") == "true":
        diag_raw = env.get("PHREX_RUNTIME_DIAGNOSTICS_DESCRIPTOR", "")
        if diag_raw:
            if type(diag_raw) is not str or len(diag_raw) > 1024:
                raise ValueError("Invalid diagnostic descriptor")
            diag = decode(diag_raw.encode("utf-8"), 1024)
            if type(diag) is not dict or diag.get("digest") == credential.digest:
                raise ValueError("Independent cloud credential required")

    return CloudConfiguration(port, credential)


def configuration_observation(env, *, clock=time):
    """Sanitized static config assessment; never imply runtime registration or inference."""
    try:
        settings = parse_cloud_configuration(env, clock=clock)
        if settings is None:
            return {"configuration": "disabled", "credential_remaining_seconds": None}
        remaining = max(0, int(settings.credential.expires_at - clock()))
        if remaining == 0:
            return {"configuration": "invalid or expired", "credential_remaining_seconds": None}
        return {"configuration": "valid static settings", "credential_remaining_seconds": remaining}
    except Exception:
        return {"configuration": "invalid or expired", "credential_remaining_seconds": None}
