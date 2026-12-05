"""Cloud-first for explicitly public input; operational evidence stays local."""
import os
from response_attribution import AttributedAnswer
import re
import requests
from time import monotonic

CLOUD_ADMISSION_SECONDS = 45
from adaptive_metrics import measure, fallback
from neural_engine import CloudIntelligence
from cloud_provider import GroqProvider
from gemini_provider import GeminiProvider
from openrouter_provider import OpenRouterProvider
from cerebras_provider import CerebrasProvider

PROVIDERS = {"gemini": ("Gemini", GeminiProvider, "gemini-2.5-flash"), "openrouter": ("OpenRouter", OpenRouterProvider, "openai/gpt-oss-20b:free"), "cerebras": ("Cerebras", CerebrasProvider, "gpt-oss-120b")}

def additional_provider(provider):
    name, factory, model = PROVIDERS[provider]
    prefix = "PHREX_" + provider.upper() + "_"
    key = os.getenv(prefix + "API_KEY", "").strip()
    if not key or os.getenv(prefix + "FREE_TIER_CONFIRMED") != "true":
        return name + " credential or free-tier confirmation missing", None
    if os.getenv(prefix + "MODEL") != model:
        return name + " explicit model confirmation required", None
    try:
        requests_limit = int(os.getenv(prefix + "DAILY_REQUESTS", "0"))
        token_limit = int(os.getenv(prefix + "DAILY_RESERVED_TOKENS", "0"))
        if not 1 <= requests_limit <= 10000 or not 512 <= token_limit <= 5120000:
            raise ValueError()
        from cloud_quota import CloudQuota
        from runtime_paths import data_root
        quota = CloudQuota(data_root() / (provider + "-quota.db"), requests_limit, token_limit)
        return name + " configured; live readiness unverified", factory(key, model, quota)
    except (KeyError, ValueError):
        return name + " quota configuration invalid", None


def cloud_configuration():
    if os.getenv("PHREX_CLOUD_ENABLED") != "true":
        return "disabled", None
    provider = os.getenv("PHREX_CLOUD_PROVIDER", "ollama").strip().lower()
    if provider == "auto":
        order = os.getenv("PHREX_CLOUD_ORDER", "").split(",")
        order = [x.strip().lower() for x in order]
        if not order or len(order) != len(set(order)) or any(x not in ("groq", *PROVIDERS) for x in order):
            return "invalid explicit provider order", None
        engines = [(name, single_provider(name)[1]) for name in order]
        engines = [(name, engine) for name, engine in engines if engine is not None]
        return ("auto configured; live readiness unverified", ProviderChain(engines)) if engines else ("no authorized cloud providers", None)
    return single_provider(provider)

def single_provider(provider):
    if os.getenv("PHREX_CLOUD_ENABLED") != "true":
        return "disabled", None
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
        from model_quota import ModelQuota
        return "Groq configured; live readiness unverified", GroqProvider(
            key, quota=quota, model_quota=ModelQuota(data_root() / "groq-model-quota.db"),
            advanced=os.getenv("PHREX_GROQ_ADVANCED_ENABLED") == "true")
    if provider in PROVIDERS:
        return additional_provider(provider)
    if provider == "ollama":
        return "legacy cloud disabled; quota-controlled provider required", None
    return "unsupported provider", None


class ProviderChain:
    def __init__(self, engines):
        self.engines = tuple(engines)

    def answer(self, question, **identity):
        if identity.get("public_approved") is not True or not classify(question)[1]:
            raise PermissionError("Public question required")
        deadline = monotonic() + CLOUD_ADMISSION_SECONDS
        for name, engine in self.engines:
            if monotonic() >= deadline:
                break
            label = "Groq" if name == "groq" else PROVIDERS[name][0]
            try:
                return measure(label, lambda: engine.answer(question, **identity))
            except (requests.RequestException, RuntimeError):
                continue
        raise RuntimeError("Authorized cloud providers unavailable")


def configured_cloud():
    return cloud_configuration()[1]


def public_answer(cloud, local, question, *, progress=None, **identity):
    progress = progress or (lambda stage: None)
    if cloud is not None:
        try:
            progress("Neural Cloud | Processing public request")
            name = next((label for label, cls in [("Groq", GroqProvider)] + [(v[0], v[1]) for v in PROVIDERS.values()] if isinstance(cloud, cls)), None)
            call = lambda: cloud.answer(question, public_approved=True, **identity)
            return AttributedAnswer(measure("Neural Cloud", lambda: measure(name, call) if name else call()), "Neural Cloud")
        except (requests.RequestException, RuntimeError):
            fallback()
    from intelligence import LocalIntelligence
    if (os.getenv("PHREX_NEURAL_LITE_ENABLED") == "true"
            and classify(question)[1] and len(question) <= 512
            and isinstance(local, LocalIntelligence)):
        progress("Neural Lite | Processing general knowledge")
        return AttributedAnswer(measure("Neural Lite", lambda: LocalIntelligence(
            "llama3.2:latest", lightweight=True).answer(question, {}, **identity)), "Neural Lite")
    progress("Neural Core | Processing local request")
    return AttributedAnswer(measure("Neural Core", lambda: local_public_answer(local, question, **identity)), "Neural Core")


def local_public_answer(local, question, **identity):
    from inference_admission import ResourceBusy
    from intelligence import LocalIntelligence
    try:
        return local.answer(question, {}, **identity)
    except ResourceBusy:
        raise
    except RuntimeError as exc:
        if (os.getenv("PHREX_LOCAL_FALLBACK_ENABLED") != "true"
                or not classify(question)[1]
                or not isinstance(local, LocalIntelligence)
                or local.model == "llama3.2:latest"
                or str(exc) not in ("Local inference unavailable", "Local inference returned no answer")):
            raise
        from provider_audit import emit
        emit("provider_fallback", engine="Neural Core")
        return LocalIntelligence("llama3.2:latest").answer(question, {}, **identity)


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
