"""Fixed-target Windows Credential Manager adapter. No credential enumeration."""
import os
import re
import ctypes
from ctypes import wintypes

TARGET="CodePhrex/PhrexStandalone/GitHubReadOnly/v1"
NOT_FOUND=1168

def validate(token):
    if type(token) is not str or not re.fullmatch(r"github_pat_[A-Za-z0-9_]{20,500}",token):
        raise ValueError("Invalid fine-grained token format")
    return token

class Credential(ctypes.Structure):
    _fields_=[("Flags",wintypes.DWORD),("Type",wintypes.DWORD),
        ("TargetName",wintypes.LPWSTR),("Comment",wintypes.LPWSTR),
        ("LastWritten",wintypes.FILETIME),("CredentialBlobSize",wintypes.DWORD),
        ("CredentialBlob",ctypes.POINTER(ctypes.c_ubyte)),("Persist",wintypes.DWORD),
        ("AttributeCount",wintypes.DWORD),("Attributes",ctypes.c_void_p),
        ("TargetAlias",wintypes.LPWSTR),("UserName",wintypes.LPWSTR)]

def api():
    if os.name!="nt": raise OSError("Windows credential storage unavailable")
    lib=ctypes.WinDLL("advapi32",use_last_error=True)
    ptr=ctypes.POINTER(Credential)
    lib.CredReadW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.POINTER(ptr)]
    lib.CredReadW.restype=wintypes.BOOL
    lib.CredWriteW.argtypes=[ptr,wintypes.DWORD]
    lib.CredWriteW.restype=wintypes.BOOL
    lib.CredDeleteW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD]
    lib.CredDeleteW.restype=wintypes.BOOL
    lib.CredFree.argtypes=[ctypes.c_void_p]
    lib.CredFree.restype=None
    return lib

def _load(target, validator):
    lib=api()
    ptr=ctypes.POINTER(Credential)()
    if not lib.CredReadW(target,1,0,ctypes.byref(ptr)):
        if ctypes.get_last_error()==NOT_FOUND: return None
        raise OSError("Credential read failed")
    try:
        n=ptr.contents.CredentialBlobSize
        if not 1<=n<=511 or not ptr.contents.CredentialBlob:
            raise ValueError("Invalid stored credential")
        return validator(ctypes.string_at(ptr.contents.CredentialBlob,n).decode("ascii"))
    finally:
        lib.CredFree(ptr)

def _save(target, token, validator, label):
    raw=validator(token).encode("ascii")
    buf=(ctypes.c_ubyte*len(raw)).from_buffer_copy(raw)
    try:
        entry=Credential()
        entry.Type=1
        entry.TargetName=target
        entry.CredentialBlobSize=len(raw)
        entry.CredentialBlob=ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte))
        entry.Persist=2
        entry.UserName=label
        if not api().CredWriteW(ctypes.byref(entry),0):
            raise OSError("Credential write failed")
    finally:
        ctypes.memset(buf,0,len(raw))

def _forget(target):
    if api().CredDeleteW(target,1,0): return True
    if ctypes.get_last_error()==NOT_FOUND: return False
    raise OSError("Credential deletion failed")

def load():
    return _load(TARGET, validate)

def save(token):
    _save(TARGET, token, validate, "PHREX read-only project token")

def forget():
    return _forget(TARGET)

def acquire(prompt, *, remember=False, force=False):
    if not (remember or force):
        try:
            token=load()
            if token: return token,"Windows Credential Manager"
        except (OSError,ValueError):
            pass
    token=validate(prompt())
    if remember:
        save(token)
        return token,"Windows Credential Manager (saved this session)"
    return token,"manual entry"
