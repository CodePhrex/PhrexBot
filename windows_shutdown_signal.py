"""Local Windows shutdown event with explicit SYSTEM/administrator/service access.
No network listener, persistent request file, or privilege changes.
"""
import ctypes
import os
from ctypes import wintypes

NAME = r"Global\CodePhrex.PhrexIntelligence.Shutdown.v1"
SERVICE_SID = "S-1-5-80-670023778-215972543-2823716182-409372071-1658949830"
# Service SID is deterministically derived from the installed service name.
# CreateEventW requests EVENT_ALL_ACCESS for the creating identity.
SDDL = "D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;" + SERVICE_SID + ")"
EVENT_MODIFY_STATE = 2
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
ERROR_ALREADY_EXISTS = 183

class SecurityAttributes(ctypes.Structure):
    _fields_ = [("nLength", wintypes.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p),
                ("bInheritHandle", wintypes.BOOL)]

def libraries():
    if os.name != "nt":
        raise OSError("Windows required")
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    k.CreateEventW.argtypes = [ctypes.POINTER(SecurityAttributes), wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    k.CreateEventW.restype = wintypes.HANDLE
    k.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k.OpenEventW.restype = wintypes.HANDLE
    k.SetEvent.argtypes = [wintypes.HANDLE]
    k.SetEvent.restype = wintypes.BOOL
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.CloseHandle.restype = wintypes.BOOL
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.LocalFree.argtypes = [ctypes.c_void_p]
    k.LocalFree.restype = ctypes.c_void_p
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)]
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
    return k,a

class ShutdownEvent:
    def __init__(self):
        self.kernel, a = libraries()
        descriptor = ctypes.c_void_p()
        if not a.ConvertStringSecurityDescriptorToSecurityDescriptorW(SDDL,1,ctypes.byref(descriptor),None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            attributes = SecurityAttributes(ctypes.sizeof(SecurityAttributes),descriptor,False)
            ctypes.set_last_error(0)
            handle = self.kernel.CreateEventW(ctypes.byref(attributes),True,False,NAME)
            error = ctypes.get_last_error()
            if not handle:
                raise ctypes.WinError(error)
            if error == ERROR_ALREADY_EXISTS:
                self.kernel.CloseHandle(handle)
                raise RuntimeError("Shutdown event already exists")
            self.handle = handle
        finally:
            self.kernel.LocalFree(descriptor)

    def wait(self, seconds):
        if not 0 <= seconds <= 1:
            raise ValueError("Invalid wait")
        result = self.kernel.WaitForSingleObject(self.handle,int(seconds*1000))
        if result == WAIT_OBJECT_0:
            return True
        if result == WAIT_TIMEOUT:
            return False
        raise OSError("Shutdown event wait failed")

    def is_set(self):
        return self.wait(0)

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None

def request_shutdown():
    k,_ = libraries()
    handle = k.OpenEventW(EVENT_MODIFY_STATE,False,NAME)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not k.SetEvent(handle):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k.CloseHandle(handle)

if __name__ == "__main__":
    request_shutdown()
