"""Disabled-by-default transcription boundary; no Slack download or persistence."""
from groq_registry import require_model

def transcribe(audio, *, enabled=False, consent=False, authorized=False,
               model="whisper-large-v3-turbo", transport=None, reserve=None):
    if enabled is not True or consent is not True or authorized is not True:
        raise PermissionError("Voice transcription not authorized")
    require_model(model, "transcription")
    if type(audio) is not bytes or not 1 <= len(audio) <= 5*1024*1024:
        raise ValueError("Invalid audio size")
    if not callable(transport) or not callable(reserve):
        raise RuntimeError("Voice transport or quota unavailable")
    # The trusted quota adapter must validate decoded duration and reserve audio units.
    reserve(model, audio)
    try:
        result = transport(model, audio)
    except Exception:
        raise RuntimeError("Voice transcription unavailable") from None
    if not isinstance(result, str) or not result.strip() or len(result)>12000:
        raise RuntimeError("Invalid transcription")
    return result
