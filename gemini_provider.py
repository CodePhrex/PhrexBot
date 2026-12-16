"""Opt-in Gemini adapter; no operational evidence or automatic activation."""
import requests
from cloud_provider import ProviderCircuit

class GeminiProvider:
    def __init__(self, api_key, model, quota, session=None):
        if not isinstance(api_key, str) or not api_key.strip() or model != "gemini-2.5-flash" or quota is None:
            raise ValueError("Explicit Gemini configuration required")
        self._key = api_key
        self.model = model
        self.quota = quota
        self.session = session or requests.Session()
        if session is None:
            self.session.trust_env = False
        self.circuit = ProviderCircuit()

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
            self.quota.reserve()
            with self.session.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent", headers={"x-goog-api-key": self._key}, json={"contents": [{"role": "user", "parts": [{"text": canonical}]}], "generationConfig": {"maxOutputTokens": 256, "thinkingConfig": {"thinkingBudget": 0}}}, timeout=(5,30), allow_redirects=False) as response:
                if response.status_code != 200:
                    self.circuit.failure(response.status_code, response.headers.get("Retry-After"))
                    raise RuntimeError("Gemini unavailable: HTTP " + str(response.status_code))
                payload = response.json()
                from token_usage import record
                record("Gemini", payload)
                parts = payload["candidates"][0]["content"]["parts"]
                content = "".join(p["text"] for p in parts if not p.get("thought") and isinstance(p.get("text"), str))
                if not content.strip():
                    self.circuit.failure()
                    raise RuntimeError("Gemini returned no answer")
                return content[:12000]
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
            self.circuit.failure()
            raise RuntimeError("Gemini request failed") from None
        finally:
            self.circuit.lock.release()
