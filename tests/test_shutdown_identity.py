import unittest
from windows_shutdown_signal import SERVICE_SID, SDDL

class ShutdownIdentityTests(unittest.TestCase):
    def test_service_sid(self):
        import hashlib
        import struct
        digest=hashlib.sha1("PhrexIntelligence".upper().encode("utf-16-le")).digest()
        expected="S-1-5-80-"+"-".join(map(str,struct.unpack("<5I",digest)))
        self.assertEqual(SERVICE_SID,expected)
    def test_exact_principals(self):
        self.assertEqual(SDDL,"D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GA;;;"+SERVICE_SID+")")
