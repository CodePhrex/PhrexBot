"""Explicit local inference probe; no operational evidence or raw output."""
import threading
import time
import requests

_LOCK = threading.Lock()
_OBSERVATION = None

def latest_observation(model):
    item = _OBSERVATION
    if item is None or item[0] != model:
        return "AI inference: not tested"
    age = max(0, int(time.monotonic() - item[1]))
    return f"AI inference: {item[2]}; last test {age}s ago"

def record(model, result):
    global _OBSERVATION
    _OBSERVATION = (model, time.monotonic(), result)
    return "AI inference: " + result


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
                return record(model, "unavailable")
            content = response.json()["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                return record(model, "no answer")
            return record(model, f"response generated; duration {int((time.monotonic()-start)*1000)}ms")
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return record(model, "unavailable")
    finally:
        _LOCK.release()
