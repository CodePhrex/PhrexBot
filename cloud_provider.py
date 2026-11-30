from typing import Protocol
import requests

class CloudProvider(Protocol):
    def answer(self, question, *, user_id, team_id, expected_team, administrators, public_approved=False): ...

class GroqProvider:
    def __init__(self, api_key, session=None):
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Groq credential required")
        self._key = api_key
        self.session = session or requests.Session()

    def answer(self, question, *, user_id, team_id, expected_team, administrators, public_approved=False):
        if public_approved is not True or not expected_team or team_id != expected_team or not user_id or user_id == "*" or user_id not in administrators:
            raise PermissionError("Cloud intelligence not authorized")
        from adaptive_routing import classify
        canonical = question.strip().lower().rstrip(".!? ") if isinstance(question, str) else ""
        if not canonical or len(canonical) > 4000 or not classify(canonical)[1] or classify(canonical)[0] != canonical:
            raise PermissionError("Public question required")
        try:
            with self.session.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer " + self._key}, json={"model": "openai/gpt-oss-20b", "messages": [{"role": "user", "content": canonical}], "max_completion_tokens": 256}, timeout=(5, 30), allow_redirects=False) as response:
                if response.status_code != 200:
                    raise RuntimeError("Groq unavailable: HTTP " + str(response.status_code))
                content = response.json()["choices"][0]["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    raise RuntimeError("Groq returned no answer")
                return content[:12000]
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            raise RuntimeError("Groq request failed") from None
