import unittest
from unittest.mock import Mock
from service_shutdown import run_socket

class ShutdownTests(unittest.TestCase):
    def test_return(self):
        handler, stop = Mock(), Mock()
        run_socket(lambda: handler, (stop,))
        stop.set.assert_called_once(); handler.close.assert_called_once()
    def test_interrupt(self):
        handler, stop = Mock(), Mock()
        handler.start.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt): run_socket(lambda: handler, (stop,))
        stop.set.assert_called_once(); handler.close.assert_called_once()
    def test_factory_failure(self):
        stop = Mock(); factory = Mock(side_effect=RuntimeError)
        with self.assertRaises(RuntimeError): run_socket(factory, (stop,))
        stop.set.assert_called_once()
