"""Host-only service lifecycle registration for the opt-in cloud probe.

This starts no provider request; endpoint credentials and configuration must
come from an independently authorized service administrator. No registry writes,
credential issuance, auto-deployment or automatic provider activation.
"""
import re
from contextlib import ExitStack
from gateway_protocol import decode
from standalone_client_cloud_credentials import parse_descriptor
from standalone_client_cloud_transport import cloud_transport
from standalone_cloud_verification import CloudVerifier


def register_cloud_verification(stack, *, env, verifier, audit, transport=cloud_transport, clock=None):
    if env.get("PHREX_STANDALONE_CLOUD_ENABLED") != "true":
        return None
    try:
        if env.get("PHREX_CLOUD_ENABLED") != "true":
            raise ValueError("Cloud provider not explicitly enabled")
        if type(verifier) is not CloudVerifier or not verifier.client_configured():
            raise ValueError("Quota-controlled cloud adapter unavailable")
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
        with ExitStack() as pending:
            bound = pending.enter_context(transport(credential=credential, verifier=verifier,
                                                      port=port, **options))
            if bound != port:
                raise ValueError("Unexpected cloud endpoint port")
            stack.enter_context(pending.pop_all())
    except Exception:
        audit.warning("Standalone cloud verification transport unavailable")
        return None
    audit.info("Standalone cloud verification transport registered; inference not tested")
    return bound
