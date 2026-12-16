"""Restricted free-model adapter; not enabled by routing."""
import requests
from cloud_provider import ProviderCircuit

class OpenRouterProvider:
    def __init__(self, api_key, model, quota, session=None):
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("OpenRouter credential required")
        if model != "openai/gpt-oss-20b:free" or quota is None:
            raise ValueError("Explicit free model and quota required")
        self._key = api_key
        self.session = session or requests.Session()
        if session is None:
            self.session.trust_env = False
        self.circuit = ProviderCircuit()
        self.quota = quota

    def answer(self, question, *, user_id, team_id, expected_team, administrators, public_approved=False):
        if public_approved is not True or not expected_team or team_id != expected_team or not user_id or user_id == "*" or user_id not in administrators:
            raise PermissionError("Cloud intelligence not authorized")
        return self._answer_public(question)

    def verify_client(self, authorization, principal):
        """Internal fixed-prompt probe; no Slack identity or arbitrary question."""
        from standalone_client_cloud_policy import require_client_probe, PROBE_PROMPT
        require_client_probe(authorization, principal)
        if self.quota is None:
            raise PermissionError("Quota-controlled provider required")
        return self._answer_public(PROBE_PROMPT)

    def _answer_public(self, question):
        # Called only after one of the explicit authorization paths above.
        from adaptive_routing import classify
        canonical = question.strip().lower().rstrip(".!? ") if isinstance(question, str) else ""
        if not canonical or len(canonical) > 4000 or not classify(canonical)[1] or classify(canonical)[0] != canonical:
            raise PermissionError("Public question required")
        self.circuit.acquire()
        try:
            if self.quota is not None:
                self.quota.reserve()
            with self.session.post("https://openrouter.ai/api/v1/chat/completions", headers={"Authorization": "Bearer " + self._key}, json={"model": "openai/gpt-oss-20b:free", "messages": [{"role": "user", "content": canonical}], "max_tokens": 256, "provider": {"allow_fallbacks": False, "max_price": {"prompt": 0, "completion": 0}}}, timeout=(5, 30), allow_redirects=False) as response:
                if response.status_code != 200:
                    self.circuit.failure(response.status_code, response.headers.get("Retry-After"))
                    raise RuntimeError("OpenRouter unavailable: HTTP " + str(response.status_code))
                payload = response.json()
                from token_usage import record
                record("OpenRouter", payload)
                content = payload["choices"][0]["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    self.circuit.failure()
                    raise RuntimeError("OpenRouter returned no answer")
                return content[:12000]
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            self.circuit.failure()
            raise RuntimeError("OpenRouter request failed") from None
        finally:
            self.circuit.lock.release()
