"""Host-only service lifecycle registration for the opt-in cloud probe.

This starts no provider request; endpoint credentials and configuration must
come from an independently authorized service administrator. No registry writes,
credential issuance, auto-deployment or automatic provider activation.
"""
from contextlib import ExitStack
from standalone_client_cloud_config import parse_cloud_configuration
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
        settings = parse_cloud_configuration(env, clock=clock)
        if settings is None:
            return None
        port, credential = settings.port, settings.credential
        options = {} if clock is None else {"clock": clock}
        with ExitStack() as pending:
            bound = pending.enter_context(transport(credential=credential, verifier=verifier,
                                                      port=port, lifecycle_audit=audit, **options))
            if bound != port:
                raise ValueError("Unexpected cloud endpoint port")
            stack.enter_context(pending.pop_all())
    except Exception:
        audit.warning("Standalone cloud verification transport unavailable")
        return None
    audit.info("Standalone cloud verification transport registered; inference not tested")
    return bound
