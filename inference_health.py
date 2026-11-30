"""Explicit local inference probe; no operational evidence or raw output."""
import threading
import time
import requests

_LOCK = threading.Lock()


def probe(*, user, team, expected_team, administrators, model):
    if not user or user == "*" or not expected_team or team != expected_team or user not in administrators:
        raise PermissionError("Administrator access required")
    if not model or model.lower().endswith((":cloud", "-cloud")):
        return "AI inference: local model not configured"
    if not _LOCK.acquire(blocking=False):
        return "AI inference: diagnostic already running"
    start = time.monotonic()
    try:
        with requests.post("http://127.0.0.1:11434/api/chat", json={"model": model, "stream": False, "messages": [{"role": "user", "content": "Reply with the word ready."}], "options": {"num_predict": 16}}, timeout=(3, 90), allow_redirects=False) as response:
            if response.status_code != 200:
                return "AI inference: unavailable"
            content = response.json()["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                return "AI inference: no answer"
            return f"AI inference: response generated; duration {int((time.monotonic()-start)*1000)}ms"
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return "AI inference: unavailable"
    finally:
        _LOCK.release()
