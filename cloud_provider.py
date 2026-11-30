from typing import Protocol
from groq_registry import DEFAULT_CHAT, require_model
import requests
from threading import Lock
from time import monotonic

class CloudProvider(Protocol):
    def answer(self, question, *, user_id, team_id, expected_team, administrators, public_approved=False): ...

class ProviderCircuit:
    """Single-flight admission and process-lifetime suspension."""
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.lock = Lock()
        self.until = 0

    def status(self):
        until = self.until
        if until == float("inf"):
            return "suspended"
        if self.lock.locked():
            return "busy"
        if self.clock() < until:
            return "cooling down"
        return "eligible; live readiness unverified"

    def acquire(self):
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("Cloud provider busy")
        if self.clock() < self.until:
            self.lock.release()
            raise RuntimeError("Cloud provider cooling down")

    def failure(self, status=None, retry_after=None):
        if status in (401, 402, 403):
            self.until = float("inf")
        elif status == 429:
            try:
                delay = max(60, int(retry_after))
            except (ValueError, TypeError, OverflowError):
                delay = 60
            self.until = self.clock() + min(delay, 86400)
        else:
            self.until = self.clock() + 30


class GroqProvider:
    def __init__(self, api_key, session=None, quota=None, *, model_quota=None, advanced=False):
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Groq credential required")
        self._model = require_model(DEFAULT_CHAT, "chat")
        self.model_quota = model_quota
        self.advanced = advanced is True and model_quota is not None
        self._key = api_key
        self.session = session or requests.Session()
        if session is None:
            self.session.trust_env = False
        self.circuit = ProviderCircuit()
        self.quota = quota

    def answer(self, question, *, user_id, team_id, expected_team, administrators, public_approved=False):
        if public_approved is not True or not expected_team or team_id != expected_team or not user_id or user_id == "*" or user_id not in administrators:
            raise PermissionError("Cloud intelligence not authorized")
        from adaptive_routing import classify
        canonical = question.strip().lower().rstrip(".!? ") if isinstance(question, str) else ""
        if not canonical or len(canonical) > 4000 or not classify(canonical)[1] or classify(canonical)[0] != canonical:
            raise PermissionError("Public question required")
        self.circuit.acquire()
        try:
            if self.quota is not None:
                self.quota.reserve()
            from groq_selection import select_model
            model = select_model(canonical, self.advanced)
            if self.model_quota is not None:
                from model_quota import ModelQuotaExhausted
                try:
                    self.model_quota.reserve(model)
                except ModelQuotaExhausted:
                    if not self.advanced:
                        raise
                    alternative = DEFAULT_CHAT if model != DEFAULT_CHAT else "openai/gpt-oss-120b"
                    model = require_model(alternative, "chat")
                    self.model_quota.reserve(model)
            with self.session.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + self._key}, json={"model": model, "messages": [{"role": "user", "content": canonical}], "max_completion_tokens": 256}, timeout=(5, 30), allow_redirects=False) as response:
                if response.status_code != 200:
                    self.circuit.failure(response.status_code, response.headers.get("Retry-After"))
                    raise RuntimeError("Groq unavailable: HTTP " + str(response.status_code))
                payload = response.json()
                from token_usage import record
                record("Groq", payload)
                content = payload["choices"][0]["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    self.circuit.failure()
                    raise RuntimeError("Groq returned no answer")
                return content[:12000]
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            self.circuit.failure()
            raise RuntimeError("Groq request failed") from None
        finally:
            self.circuit.lock.release()
