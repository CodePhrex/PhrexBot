"""Explicit administrator-controlled descriptor publication.

The caller must provision and verify the HKLM ACL before use. No scheduled
task or privilege elevation is created here. Secrets never enter the registry.
"""
import json
import ctypes
import os
from time import time
from gateway_auth import new_credential, credential_digest
from standalone_runtime_credentials import save, load, forget, parse_descriptor
from standalone_runtime_renewal import KEY, VALUE, read_descriptor

def elevated():
    return os.name == "nt" and bool(ctypes.windll.shell32.IsUserAnAdmin())

def write_descriptor(descriptor):
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, KEY, 0,
                        winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
        winreg.SetValueEx(key, VALUE, 0, winreg.REG_SZ,
                          json.dumps(descriptor, sort_keys=True))

def publish(*, reader=read_descriptor, writer=write_descriptor, authorize=elevated,
            deliver=save, previous_secret=load, remove=forget, clock=time):
    """Rotate an existing identity, using an already protected registry key.

    Single administrator writer required. A failed write restores the prior
    client credential when possible; no automatic retry or secret logging.
    """
    if not authorize():
        raise PermissionError("Elevated administrator required")
    old=reader()
    if type(old) is not dict or type(old.get("expires_at")) is not int:
        raise ValueError("Invalid existing descriptor")
    # Validate structure and identity even after expiration using its own
    # issuance window; replacement is validated against the actual clock.
    parse_descriptor(old, clock=lambda:old["expires_at"]-1)
    now=int(clock())
    expiry=now+3600
    if expiry <= old["expires_at"]:
        raise ValueError("Renewal must extend expiry")
    secret=new_credential()
    descriptor=dict(old,digest=credential_digest(secret),expires_at=expiry)
    parse_descriptor(descriptor,clock=clock)
    prior=previous_secret()
    deliver(secret)
    try:
        writer(descriptor)
    except Exception:
        if prior is None:
            remove()
        else:
            deliver(prior)
        raise
    return expiry
