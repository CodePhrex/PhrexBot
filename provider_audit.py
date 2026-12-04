"""Request-scoped telemetry; no prompts, responses or exception messages."""
from contextvars import ContextVar
from contextlib import contextmanager
from time import monotonic
import re
import requests

_sink = ContextVar("provider_audit_sink", default=None)
ENGINES = frozenset(("Neural Core", "Neural Lite", "Neural Cloud", "Groq", "Gemini", "OpenRouter", "Cerebras", "Operational Intelligence"))
FAILURES = frozenset(("timeout", "connection", "authorization", "resource_busy", "cancelled", "internal", "delivery"))

@contextmanager
def audit_scope(sink):
    token = _sink.set(sink)
    try:
        yield
    finally:
        _sink.reset(token)

def emit(event, **fields):
    sink = _sink.get()
    if sink is not None:
        try:
            sink(event, **fields)
        except Exception:
            pass

def failure(exc):
    from inference_admission import ResourceBusy
    from execution_deadline import ExecutionCancelled
    if isinstance(exc, ExecutionCancelled):
        return "cancelled"
    if isinstance(exc, ResourceBusy):
        return "resource_busy"
    if isinstance(exc, (TimeoutError, requests.exceptions.Timeout)):
        return "timeout"
    if isinstance(exc, requests.exceptions.ConnectionError):
        return "connection"
    if isinstance(exc, PermissionError):
        return "authorization"
    return "internal"

def attempt(engine, call):
    if engine not in ENGINES:
        return call()
    start = monotonic()
    emit("provider_attempt_started", engine=engine)
    try:
        result = call()
    except Exception as exc:
        emit("provider_attempt_failed", engine=engine, duration_ms=int((monotonic()-start)*1000), failure_code=failure(exc))
        raise
    emit("provider_attempt_completed", engine=engine, duration_ms=int((monotonic()-start)*1000))
    return result

def model_selected(model, lightweight):
    # Configuration-derived model identifiers only, never arbitrary request text.
    if isinstance(model, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", model):
        emit("provider_model_selected", engine="Neural Lite" if lightweight else "Neural Core", model=model)
