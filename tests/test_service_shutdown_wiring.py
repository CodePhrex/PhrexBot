import unittest
from unittest.mock import Mock
from service_entry import run_service_runtime

class ServiceShutdownWiringTests(unittest.TestCase):
    def test_event_lifetime(self):
        event=Mock()
        factory=Mock(return_value=event)
        def run(shutdown_requested):
            self.assertIs(shutdown_requested,event)
            event.close.assert_not_called()
        run_service_runtime(run,factory)
        factory.assert_called_once_with()
        event.close.assert_called_once_with()

    def test_runtime_failure_closes_event(self):
        event=Mock()
        run=Mock(side_effect=RuntimeError("runtime failure"))
        with self.assertRaises(RuntimeError):
            run_service_runtime(run,lambda:event)
        event.close.assert_called_once_with()

    def test_event_creation_failure_refuses_start(self):
        run=Mock()
        with self.assertRaises(OSError):
            run_service_runtime(run,Mock(side_effect=OSError("event unavailable")))
        run.assert_not_called()
