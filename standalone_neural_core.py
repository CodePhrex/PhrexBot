"""Explicit local-only inference transport for standalone Neural Core.

No memory, tools, cloud fallback or production configuration. Loopback
transport alone cannot attest the Ollama daemon's outbound network policy.
Only the approved local model and expected digest are accepted.
"""
import json
import requests
from time import monotonic

BASE="http://127.0.0.1:11434"
MODEL="llama3.2:latest"
DIGEST="a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72"
MAX_BYTES=262144

class CoreUnavailable(RuntimeError):
    pass

def _request(session,method,path,payload=None,deadline=10):
    started=monotonic()
    try:
        kwargs=dict(timeout=(2, min(deadline, 5 if method=="GET" else 60)),
                    allow_redirects=False,stream=True)
        if payload is not None:
            kwargs["json"]=payload
        with session.request(method,BASE+path,**kwargs) as response:
            if response.status_code!=200:
                raise CoreUnavailable("Local provider unavailable")
            data=bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                if monotonic()-started>deadline:
                    raise CoreUnavailable("Local provider response exceeded deadline")
                data.extend(chunk)
                if len(data)>MAX_BYTES:
                    raise CoreUnavailable("Local provider response exceeded budget")
        result=json.loads(data)
        if type(result) is not dict:
            raise CoreUnavailable("Invalid local provider response")
        return result
    except (requests.RequestException,ValueError,UnicodeError,RecursionError):
        raise CoreUnavailable("Local provider request failed") from None

def _verify(session):
    data=_request(session,"GET","/api/tags")
    models=data.get("models")
    if type(models) is not list:
        raise CoreUnavailable("Invalid local model inventory")
    matches=[m for m in models if type(m) is dict and m.get("name")==MODEL]
    if len(matches)!=1 or matches[0].get("digest")!=DIGEST or matches[0].get("remote_model") or matches[0].get("remote_host"):
        raise CoreUnavailable("Approved local model not verified")

def model_available():
    """Verify advertised inventory, not inference readiness or egress isolation."""
    with requests.Session() as session:
        session.trust_env=False
        try:
            _verify(session)
        except CoreUnavailable:
            return False
    return True

def generate(prompt):
    if type(prompt) is not str or not prompt.strip() or len(prompt)>2000 or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in prompt):
        raise ValueError("Invalid local prompt")
    with requests.Session() as session:
        session.trust_env=False
        _verify(session)
        data=_request(session,"POST","/api/generate",{
            "model":MODEL,"prompt":prompt,"stream":False,
            "options":{"num_predict":256,"num_ctx":2048},
            "keep_alive":0},deadline=90)
    answer=data.get("response")
    if data.get("model")!=MODEL or data.get("done") is not True or type(answer) is not str or not answer.strip() or len(answer)>16000:
        raise CoreUnavailable("Invalid local inference result")
    if any((ord(c)<32 and c not in "\n\t") or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in answer):
        raise CoreUnavailable("Invalid local inference output")
    return answer
