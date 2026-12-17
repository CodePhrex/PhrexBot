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


def stream_generate(prompt, *, num_predict=256, keep_alive="2m", conversation=None, stats=None):
    """Yield validated text fragments; completion requires a final done frame.
    Read timeout is inactivity-based, not a guaranteed cancellation deadline.
    Closing the iterator closes the HTTP response; daemon cancellation is not assured.
    """
    if type(prompt) is not str or not prompt.strip() or len(prompt)>2000 or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in prompt):
        raise ValueError("Invalid local prompt")
    if type(num_predict) is not int or not 32<=num_predict<=512 or keep_alive not in ("0","2m","5m"):
        raise ValueError("Invalid inference options")
    if conversation is not None:
        from standalone_conversation import Conversation
        if type(conversation) is not Conversation:
            raise ValueError("Invalid conversation")
    if stats is not None:
        from standalone_telemetry import InferenceStats
        if type(stats) is not InferenceStats:
            raise ValueError("Invalid telemetry collector")
    final_frame=None
    started=monotonic()
    total=0
    chars=0
    pending=bytearray()
    done=False
    try:
        with requests.Session() as session:
            session.trust_env=False
            _verify(session)
            payload={"model":MODEL,"stream":True,
                "options":{"num_predict":num_predict,"num_ctx":2048},
                "keep_alive":0 if keep_alive=="0" else keep_alive}
            if conversation is None:
                path="/api/generate"
                payload["prompt"]=prompt
            else:
                path="/api/chat"
                payload["messages"]=conversation.messages(prompt)
            with session.request("POST",BASE+path,json=payload,
                timeout=(2,120),allow_redirects=False,stream=True) as response:
                if response.status_code!=200:
                    raise CoreUnavailable("Local provider unavailable")
                for chunk in response.iter_content(chunk_size=512):
                    total+=len(chunk)
                    if total>MAX_BYTES or monotonic()-started>300:
                        raise CoreUnavailable("Local inference exceeded response budget")
                    pending.extend(chunk)
                    while b"\n" in pending:
                        line,_,remainder=pending.partition(b"\n")
                        pending=bytearray(remainder)
                        if not line.strip():
                            continue
                        if done:
                            raise CoreUnavailable("Unexpected frame after completion")
                        frame=json.loads(line)
                        if type(frame) is not dict or frame.get("model")!=MODEL or "error" in frame or type(frame.get("done")) is not bool:
                            raise CoreUnavailable("Invalid local inference frame")
                        if conversation is None:
                            text=frame.get("response")
                        else:
                            message=frame.get("message")
                            if type(message) is not dict or message.get("role")!="assistant" or message.get("tool_calls"):
                                raise CoreUnavailable("Invalid local chat frame")
                            text=message.get("content")
                        if type(text) is not str or any((ord(x)<32 and x not in "\n\t") or ord(x)==127 or 0xD800<=ord(x)<=0xDFFF for x in text):
                            raise CoreUnavailable("Invalid local inference output")
                        chars+=len(text)
                        if chars>16000:
                            raise CoreUnavailable("Local inference exceeded text budget")
                        done=frame["done"]
                        if done:
                            final_frame=frame
                        if text:
                            yield text
                if pending.strip() or not done or not chars:
                    raise CoreUnavailable("Incomplete local inference stream")
                if stats is not None:
                    stats.capture(final_frame)
    except (requests.RequestException,ValueError,UnicodeError,RecursionError):
        raise CoreUnavailable("Local inference stream failed") from None
