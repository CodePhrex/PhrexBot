"""Approved model catalog; catalog membership does not authorize API usage."""
from types import MappingProxyType

MODELS = MappingProxyType({
    "openai/gpt-oss-20b": "chat",
    "openai/gpt-oss-120b": "chat",
    "qwen/qwen3.8-27b": "chat",
    "meta-llama/llama-prompt-guard-2-22m": "screening",
    "meta-llama/llama-prompt-guard-2-86m": "screening",
    "openai/gpt-oss-safeguard-20b": "screening",
    "whisper-large-v3": "transcription",
    "whisper-large-v3-turbo": "transcription",
    "canopylabs/orpheus-v1-english": "synthesis",
})
DEFAULT_CHAT = "openai/gpt-oss-20b"

def require_model(model, capability):
    if not isinstance(model, str) or capability not in ("chat", "screening", "transcription", "synthesis") or MODELS.get(model) != capability:
        raise ValueError("Unapproved model or incompatible capability")
    return model
