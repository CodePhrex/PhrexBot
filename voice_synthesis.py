"""Disabled by default; only fixed public phrases may reach a synthesis adapter."""
from groq_registry import require_model

PUBLIC_PHRASES = frozenset(("Hello. Systems online. Ready to assist.",
                           "You are welcome.", "Your request is complete."))

def synthesize(phrase, *, enabled=False, consent=False, authorized=False,
               model="canopylabs/orpheus-v1-english", transport=None, reserve=None):
    if enabled is not True or consent is not True or authorized is not True:
        raise PermissionError("Voice synthesis not authorized")
    require_model(model, "synthesis")
    if not isinstance(phrase, str) or phrase not in PUBLIC_PHRASES:
        raise PermissionError("Approved public phrase required")
    if not callable(transport) or not callable(reserve):
        raise RuntimeError("Voice transport or quota unavailable")
    reserve(model, phrase)
    try:
        audio = transport(model, phrase)
    except Exception:
        raise RuntimeError("Voice synthesis unavailable") from None
    if type(audio) is not bytes or not 1 <= len(audio) <= 5*1024*1024:
        raise RuntimeError("Invalid synthesis result")
    return audio
