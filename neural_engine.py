"""Separate cloud benchmark path; no production evidence accepted."""
from dataclasses import dataclass
import requests

@dataclass(frozen=True)
class CloudProbe:
    model: str
    enabled: bool = False

    def run(self, session=None):
        if self.enabled is not True:
            raise PermissionError("Cloud probe not authorized")
        if not isinstance(self.model, str) or not self.model.lower().endswith(":cloud"):
            raise ValueError("Explicit cloud model required")
        client = session or requests
        with client.post("http://127.0.0.1:11434/api/chat",
                         json={"model": self.model, "stream": False,
                               "messages": [{"role": "user", "content": "Reply with the word ready."}],
                               "options": {"num_predict": 16}},
                         timeout=(5, 30), allow_redirects=False) as response:
            return {"available": response.status_code == 200,
                    "status_code": response.status_code}


class CloudIntelligence:
    """Explicit cloud adapter for reviewed public questions only."""
    def __init__(self, model, enabled=False, session=None):
        if not isinstance(model, str) or not model.lower().endswith(":cloud"):
            raise ValueError("Explicit cloud model required")
        self.model = model
        self.enabled = enabled
        self.session = session or requests.Session()

    def answer(self, question, *, user_id, team_id, expected_team, administrators, public_approved=False):
        if self.enabled is not True or public_approved is not True or not expected_team or team_id != expected_team or not user_id or user_id == "*" or user_id not in administrators:
            raise PermissionError("Cloud intelligence not authorized")
        if not isinstance(question, str) or not question.strip() or len(question) > 4000:
            raise ValueError("Invalid question")
        with self.session.post("http://127.0.0.1:11434/api/chat", json={"model": self.model, "stream": False, "messages": [{"role": "user", "content": question}], "options": {"num_predict": 256}}, timeout=(5, 60), allow_redirects=False) as response:
            if response.status_code != 200:
                raise RuntimeError("Cloud intelligence unavailable")
            content = response.json().get("message", {}).get("content")
            if not isinstance(content, str) or not content.strip():
                raise RuntimeError("Cloud intelligence returned no answer")
            return content[:12000]
