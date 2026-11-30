"""Cloud-first for explicitly public input; operational evidence stays local."""
import os
import re
import requests
from adaptive_metrics import measure, fallback
from neural_engine import CloudIntelligence
from cloud_provider import GroqProvider

def cloud_configuration():
    if os.getenv("PHREX_CLOUD_ENABLED") != "true":
        return "disabled", None
    provider = os.getenv("PHREX_CLOUD_PROVIDER", "ollama").strip().lower()
    if provider == "groq":
        key = os.getenv("PHREX_GROQ_API_KEY", "").strip()
        if not key:
            return "Groq credential missing", None
        if os.getenv("PHREX_GROQ_FREE_TIER_CONFIRMED") != "true":
            return "Groq free-tier confirmation required", None
        try:
            requests_limit = int(os.getenv("PHREX_GROQ_DAILY_REQUESTS", "0"))
            token_limit = int(os.getenv("PHREX_GROQ_DAILY_RESERVED_TOKENS", "0"))
            if not 1 <= requests_limit <= 10000 or not 512 <= token_limit <= 5120000:
                raise ValueError()
        except ValueError:
            return "Groq quota configuration invalid", None
        from cloud_quota import CloudQuota
        from runtime_paths import data_root
        try:
            quota = CloudQuota(data_root() / "cloud-quota.db", requests_limit, token_limit)
        except (KeyError, ValueError):
            return "Groq quota storage configuration invalid", None
        return "Groq configured; live readiness unverified", GroqProvider(key, quota=quota)
    if provider == "ollama":
        model = os.getenv("PHREX_CLOUD_MODEL", "").strip()
        if model.lower().endswith(":cloud"):
            return "configured; live readiness unverified", CloudIntelligence(model, enabled=True)
        return "invalid or missing model", None
    return "unsupported provider", None


def configured_cloud():
    return cloud_configuration()[1]


def public_answer(cloud, local, question, **identity):
    if cloud is not None:
        try:
            return measure("Neural Cloud", lambda: cloud.answer(question, public_approved=True, **identity))
        except (requests.RequestException, RuntimeError):
            fallback()
    return measure("Neural Core", lambda: local.answer(question, {}, **identity))


# Closed vocabulary: never forward arbitrary free text based on a keyword guess.
PUBLIC_TOPICS = frozenset(("quantum computing", "photosynthesis", "gravity", "machine learning", "artificial intelligence", "the solar system", "relativity", "python programming", "blockchain", "calculus", "neural networks", "cloud computing"))

def classify(question):
    question = question.strip()
    mode = "auto"
    if question.startswith(("-l ", "-c ")):
        mode, question = question[1], question[3:].strip()
    if question.startswith("public: "):
        question = question[8:].strip()
    normalized = question.lower().rstrip(".!? ")
    greeting = normalized in {"hello", "hi", "hey", "thanks", "thank you", "how are you", "hello, how are you"}
    match = re.fullmatch(r"(?:explain|what is|what are|define|tell me about) (.+)", normalized)
    safe = greeting or bool(match and match.group(1) in PUBLIC_TOPICS)
    return question, mode != "l" and safe
