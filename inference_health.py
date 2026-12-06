"""Explicit local inference probe; no operational evidence or raw output."""
import threading
import hashlib
import json
import math
import os
import re
import tempfile
from runtime_paths import data_root
import time
import requests
from inference_telemetry import timing_summary
from inference_admission import admission, ResourceBusy

_LOCK = threading.Lock()
_OBSERVATION = None

def observation_path():
    return data_root() / "inference-health.json"


def model_key(model):
    return hashlib.sha256(model.encode("utf-8")).hexdigest()


def valid_result(result):
    return isinstance(result, str) and bool(re.fullmatch(r"unavailable|no answer|response generated; duration [0-9]{1,10}ms", result))


def load_observation():
    try:
        path = observation_path()
        with path.open("rb") as stream:
            raw = stream.read(4097)
        if len(raw) > 4096:
            return None
        item = json.loads(raw)
        if not isinstance(item, dict) or item.get("version") != 1:
            return None
        key, stamp, result = item["model"], item["timestamp"], item["result"]
        if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", key) or type(stamp) not in (int, float) or not math.isfinite(stamp) or not valid_result(result):
            return None
        return key, stamp, result
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        return None


def latest_observation(model):
    item = _OBSERVATION or load_observation()
    if item is None or item[0] != model_key(model):
        return "AI inference: not tested"
    age = time.time() - item[1]
    if age < 0:
        return "AI inference: observation time invalid"
    freshness = "historical; " if age > 300 else ""
    return f"AI inference: {freshness}{item[2]}; last test {int(age)}s ago"


def record(model, result):
    global _OBSERVATION
    if not valid_result(result):
        raise ValueError("Invalid diagnostic outcome")
    _OBSERVATION = (model_key(model), time.time(), result)
    temporary = None
    try:
        path = observation_path()
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = stream.name
            json.dump(dict(version=1, model=_OBSERVATION[0], timestamp=_OBSERVATION[1], result=result), stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except (OSError, ValueError, KeyError):
        return "AI inference: " + result + "; observation not saved"
    finally:
        if temporary:
            try:
                os.unlink(temporary)
            except OSError:
                pass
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
        with admission(model) as residency:
            with requests.post("http://127.0.0.1:11434/api/chat", json={"model": model, "keep_alive": residency, "stream": False, "messages": [{"role": "user", "content": "Reply with the word ready."}], "options": {"num_predict": 16, "num_ctx": 2048}}, timeout=(3, 90), allow_redirects=False) as response:
                if response.status_code != 200:
                    return record(model, "unavailable")
                payload = response.json()
                content = payload["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    return record(model, "no answer")
                return record(model, f"response generated; duration {int((time.monotonic()-start)*1000)}ms") + "; " + timing_summary(payload)
    except ResourceBusy:
        return "AI inference: deferred; local intelligence busy or CPU/memory pressure"
    except requests.Timeout:
        return record(model, "unavailable") + "; engine request timed out"
    except requests.ConnectionError:
        return record(model, "unavailable") + "; engine connection failed"
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return record(model, "unavailable")
    finally:
        _LOCK.release()
