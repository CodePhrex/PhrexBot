"""Explicit service-lifecycle registration for read-only production diagnostics."""
import re
from contextlib import ExitStack
from standalone_runtime_renewal import read_descriptor, monitor
from gateway_protocol import decode
from standalone_runtime_credentials import parse_descriptor
from standalone_runtime_host import make_snapshot
from standalone_runtime_transport import diagnostic_transport

def register_diagnostics(stack, *, env, model, router, audit, transport=diagnostic_transport, probe=None, clock=None, renewal_reader=read_descriptor, renewal_monitor=monitor):
    """Read trusted service configuration only. Fail closed without breaking Slack."""
    if env.get("PHREX_RUNTIME_DIAGNOSTICS_ENABLED") != "true":
        return None
    try:
        raw = env.get("PHREX_RUNTIME_DIAGNOSTICS_DESCRIPTOR", "")
        port_text = env.get("PHREX_RUNTIME_DIAGNOSTICS_PORT", "")
        if type(raw) is not str or len(raw) > 1024 or not re.fullmatch(r"[0-9]{1,5}", port_text):
            raise ValueError("Invalid diagnostic settings")
        port = int(port_text)
        if not 1024 <= port <= 65535:
            raise ValueError("Invalid diagnostic port")
        mode = env.get("PHREX_RUNTIME_DIAGNOSTICS_SOURCE", "static")
        if mode not in ("static", "registry"):
            raise ValueError("Invalid diagnostic source")
        if mode == "registry" and raw:
            raise ValueError("Ambiguous diagnostic descriptor source")
        descriptor = renewal_reader() if mode == "registry" else decode(raw.encode("utf-8"), 1024)
        options = {} if clock is None else {"clock": clock}
        credential = parse_descriptor(descriptor, **options)
        if probe is None:
            from ollama_readiness import readiness
            import requests
            def probe(model_name):
                with requests.Session() as session:
                    session.trust_env = False
                    return readiness(model_name, session=session)
        def cloud():
            if router is not None and getattr(router, "cloud", None) is not None:
                return "configured"
            return "disabled" if env.get("PHREX_CLOUD_ENABLED") != "true" else "unknown"
        # The independent Sentinel worker is not observed by this service.
        snapshot = make_snapshot(model=model, cloud_state=cloud,
                                 sentinel_state=lambda: "unknown", probe=probe)
        with ExitStack() as pending:
            handles = []
            if mode == "registry":
                options["host_rotation"] = handles.append
            bound = pending.enter_context(transport(credential=credential, snapshot=snapshot, port=port, **options))
            if mode == "registry":
                if len(handles) != 1:
                    raise ValueError("Missing rotation controller")
                pending.enter_context(renewal_monitor(handles[0], descriptor, audit, reader=renewal_reader))
            stack.enter_context(pending.pop_all())
    except Exception:
        audit.warning("Production diagnostic transport unavailable")
        return None
    audit.info("Production diagnostic transport registered")
    return bound
