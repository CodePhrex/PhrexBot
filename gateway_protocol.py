"""PS-02A: bounded, versioned JSON messages for trusted local gateway adapters.

This module performs serialization and validation only. It does not authenticate,
open sockets, execute commands or accept a caller-supplied identity.
"""
import json
import re
from dataclasses import dataclass
from standalone_commands import CommandResult

VERSION=1
MAX_REQUEST_BYTES=4096
MAX_RESPONSE_BYTES=160000
REQUEST_ID=re.compile(r"[0-9a-f]{32}")
STATUSES=frozenset(("ok","denied","unavailable","invalid"))
TONES=frozenset(("neutral","operational","warning","critical"))

@dataclass(frozen=True)
class CommandRequest:
    request_id: str
    command: str

def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key]=value
    return result

def reject_constant(value):
    raise ValueError("Invalid JSON constant")

def decode(raw,limit):
    if type(raw) is not bytes or not 1<=len(raw)<=limit:
        raise ValueError("Invalid message size")
    try:
        return json.loads(raw.decode("utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)
    except (UnicodeError,ValueError,RecursionError) as exc:
        raise ValueError("Invalid JSON message") from exc

def valid_string(value,limit,*,multiline=False):
    if type(value) is not str or len(value)>limit:
        return False
    if any((ord(c)<32 and not (multiline and c in "\n\t")) or
           ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in value):
        return False
    return True

def check_id(value):
    if type(value) is not str or not REQUEST_ID.fullmatch(value):
        raise ValueError("Invalid request ID")

def check_envelope(data,fields):
    if type(data) is not dict or set(data)!=fields or type(data.get("version")) is not int or data["version"]!=VERSION:
        raise ValueError("Invalid protocol envelope")
    check_id(data["request_id"])

def decode_request(raw):
    data=decode(raw,MAX_REQUEST_BYTES)
    check_envelope(data,{"version","request_id","command"})
    if not valid_string(data["command"],256):
        raise ValueError("Invalid command")
    return CommandRequest(data["request_id"],data["command"])

def encode_request(request):
    if type(request) is not CommandRequest:
        raise ValueError("Invalid request")
    check_id(request.request_id)
    if not valid_string(request.command,256):
        raise ValueError("Invalid command")
    return json.dumps({"version":VERSION,"request_id":request.request_id,"command":request.command},
                      ensure_ascii=False,separators=(",",":")).encode("utf-8")

def check_result(result):
    if type(result) is not CommandResult or type(result.status) is not str or result.status not in STATUSES or type(result.tone) is not str or result.tone not in TONES:
        raise ValueError("Invalid command result")
    if not valid_string(result.title,150) or not result.title.strip() or not valid_string(result.text,24000,multiline=True):
        raise ValueError("Invalid result content")

def encode_response(request_id,result):
    check_id(request_id)
    check_result(result)
    raw=json.dumps({"version":VERSION,"request_id":request_id,"status":result.status,
                    "title":result.title,"tone":result.tone,"text":result.text},
                   ensure_ascii=False,separators=(",",":")).encode("utf-8")
    if len(raw)>MAX_RESPONSE_BYTES:
        raise ValueError("Response exceeds byte budget")
    return raw

def decode_response(raw,expected_id):
    check_id(expected_id)
    data=decode(raw,MAX_RESPONSE_BYTES)
    check_envelope(data,{"version","request_id","status","title","tone","text"})
    if data["request_id"]!=expected_id:
        raise ValueError("Mismatched response ID")
    result=CommandResult(data["status"],data["title"],data["tone"],data["text"])
    check_result(result)
    return result
