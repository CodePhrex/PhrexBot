import os
import unittest
from unittest.mock import patch
from uuid import uuid4
import windows_shutdown_signal as signal

@unittest.skipUnless(os.name=="nt","Windows kernel event required")
class WindowsShutdownTests(unittest.TestCase):
    def setUp(self):
        self.name=patch.object(signal,"NAME",r"Local\CodePhrex.Test."+uuid4().hex)
        self.name.start()
        self.addCleanup(self.name.stop)

    def test_signal_roundtrip(self):
        event=signal.ShutdownEvent()
        self.addCleanup(event.close)
        self.assertFalse(event.is_set())
        signal.request_shutdown()
        self.assertTrue(event.wait(0.25))

    def test_duplicate_rejected(self):
        event=signal.ShutdownEvent()
        self.addCleanup(event.close)
        with self.assertRaises((RuntimeError,OSError)):
            signal.ShutdownEvent()

    def test_stale_request_rejected(self):
        with self.assertRaises(OSError):
            signal.request_shutdown()

    def test_new_event_not_signaled(self):
        event=signal.ShutdownEvent()
        signal.request_shutdown()
        event.close()
        next_event=signal.ShutdownEvent()
        self.addCleanup(next_event.close)
        self.assertFalse(next_event.is_set())
