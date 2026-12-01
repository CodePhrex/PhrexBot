"""Windows-only Sentinel launcher. No credentials are accepted on command line."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import runpy
import sys

ROLES={"listener":"ci_sentinel_listener.py","slack":"ci_sentinel_slack_worker.py","dashboard":"ci_sentinel_dashboard.py"}

class Blob(ctypes.Structure):
    _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]

def protected_setting(data,name):
    encrypted=bytes.fromhex((data/name).read_text(encoding="ascii").strip())
    buffer=(ctypes.c_ubyte*len(encrypted)).from_buffer_copy(encrypted)
    source=Blob(len(encrypted),buffer)
    result=Blob()
    crypt=ctypes.WinDLL("crypt32",use_last_error=True)
    decrypt=crypt.CryptUnprotectData
    decrypt.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    decrypt.restype=wintypes.BOOL
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.LocalFree.argtypes=[ctypes.c_void_p]
    kernel.LocalFree.restype=ctypes.c_void_p
    if not decrypt(ctypes.byref(source),None,None,None,None,1,ctypes.byref(result)):
        raise OSError("Sentinel credential unavailable")
    try:
        return ctypes.string_at(result.pbData,result.cbData).decode("utf-16-le").rstrip("\x00")
    finally:
        ctypes.memset(result.pbData,0,result.cbData)
        kernel.LocalFree(result.pbData)

def settings(role,data,read=protected_setting):
    if role not in ROLES:
        raise ValueError("Invalid Sentinel role")
    env={"PHREX_CI_DB":str(data/"incidents.sqlite3")}
    if role=="listener":
        env.update(PHREX_CI_WEBHOOK_SECRET=read(data,"webhook.dpapi"),PHREX_CI_PORT="8787")
    elif role=="slack":
        env["SLACK_BOT_TOKEN"]=read(data,"slack.dpapi")
    else:
        env["PHREX_CI_DASHBOARD_PORT"]="8788"
    return env

def main():
    if os.name!="nt" or len(sys.argv)!=2 or sys.argv[1] not in ROLES:
        raise SystemExit("Windows Sentinel launcher requires a valid role")
    role=sys.argv[1]
    data=Path(os.environ["LOCALAPPDATA"])/"CodePhrex"/"CISentinel"
    repo=Path(__file__).resolve().parent
    with (data/(role+"-startup.log")).open("a",encoding="utf-8",buffering=1) as log:
        sys.stdout=sys.stderr=log
        try:
            for key in ("PHREX_CI_WEBHOOK_SECRET","SLACK_BOT_TOKEN"):
                os.environ.pop(key,None)
            os.environ.update(settings(role,data))
            os.chdir(repo)
            sys.path.insert(0,str(repo))
            print("Starting Sentinel "+role,flush=True)
            runpy.run_path(str(repo/ROLES[role]),run_name="__main__")
        except Exception as exc:
            print("Sentinel startup failed: "+type(exc).__name__,flush=True)
            return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
