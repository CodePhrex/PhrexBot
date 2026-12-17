"""Explicitly authorized cloud inference observation.

No local fallback, arbitrary prompt, conversation context or fabricated identity.
Uses the existing authorized, quota-controlled provider adapter.
"""
from dataclasses import dataclass
from time import monotonic
from threading import Lock
from adaptive_routing import ProviderChain
from cloud_provider import GroqProvider
from gemini_provider import GeminiProvider
from openrouter_provider import OpenRouterProvider
from cerebras_provider import CerebrasProvider
from standalone_client_cloud_policy import require_client_probe, PROBE_PROMPT

_CLIENT_PROVIDERS = {GroqProvider: "Groq", GeminiProvider: "Gemini",
                     OpenRouterProvider: "OpenRouter", CerebrasProvider: "Cerebras"}
MAX_PROBE_RESPONSE = 12000
OBSERVATION_BUDGET_SECONDS = 45

@dataclass(frozen=True)
class CloudObservation:
    state: str
    elapsed_ms: int | None = None
    provider: str | None = None

class CloudVerifier:
    def __init__(self, cloud, *, clock=monotonic):
        self._cloud=cloud
        self._clock=clock
        self._lock=Lock()

    def client_configured(self):
        """Inventory only: supported configured adapter with quota, not inference readiness."""
        cloud=self._cloud
        if isinstance(cloud, ProviderChain):
            cloud=cloud.engines[0][1] if cloud.engines else None
        return type(cloud) in _CLIENT_PROVIDERS and cloud.quota is not None

    def verify(self, *, user_id, team_id, expected_team, administrators):
        if (not expected_team or team_id != expected_team or not user_id
                or user_id == "*" or user_id not in administrators):
            raise PermissionError("Administrator required")
        return self._observe(lambda cloud: cloud.answer(PROBE_PROMPT, user_id=user_id,
                             team_id=team_id, expected_team=expected_team,
                             administrators=administrators, public_approved=True))

    def verify_client(self, authorization, principal):
        require_client_probe(authorization, principal)
        return self._observe(lambda cloud: cloud.verify_client(authorization, principal),
                             client=True)

    def _observe(self, invoke, *, client=False):
        if self._cloud is None:
            return CloudObservation("not configured")
        if not self._lock.acquire(blocking=False):
            return CloudObservation("busy")
        try:
            started=self._clock()
            provider=None
            try:
                # A diagnostic probes one configured adapter, not a fallback chain.
                cloud=self._cloud
                if isinstance(cloud, ProviderChain):
                    if not cloud.engines:
                        return CloudObservation("not configured")
                    cloud=cloud.engines[0][1]
                if client:
                    provider=_CLIENT_PROVIDERS.get(type(cloud))
                    if provider is None:
                        return CloudObservation("inference unverified")
                answer=invoke(cloud)
                if not isinstance(answer,str) or not answer.strip() or len(answer)>MAX_PROBE_RESPONSE:
                    raise ValueError("Empty cloud response")
                state="inference verified"
            except Exception:
                state="inference unverified"
            elapsed=max(0,int((self._clock()-started)*1000))
            if elapsed > OBSERVATION_BUDGET_SECONDS*1000:
                state="inference unverified"
            return CloudObservation(state,elapsed,provider)
        finally:
            self._lock.release()
