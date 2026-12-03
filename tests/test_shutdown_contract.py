import unittest
from threading import Event
from unittest.mock import Mock
from shutdown_contract import run_cooperative

class ShutdownContractTests(unittest.TestCase):
    def test_pre_requested(self):
        requested=Event(); requested.set()
        factory,stop=Mock(),Mock()
        run_cooperative(factory,(stop,),requested)
        factory.assert_not_called()
        stop.set.assert_called_once()

    def test_connect_then_stop(self):
        requested=Event()
        handler,stop=Mock(),Mock()
        handler.connect.side_effect=requested.set
        run_cooperative(lambda:handler,(stop,),requested)
        handler.connect.assert_called_once()
        handler.close.assert_called_once()
        stop.set.assert_called_once()
        handler.start.assert_not_called()

    def test_connect_failure(self):
        handler,stop=Mock(),Mock()
        handler.connect.side_effect=RuntimeError("connection failed")
        with self.assertRaises(RuntimeError):
            run_cooperative(lambda:handler,(stop,),Event())
        stop.set.assert_called_once()
        handler.close.assert_called_once()

    def test_factory_failure(self):
        factory=Mock(side_effect=RuntimeError)
        stop=Mock()
        with self.assertRaises(RuntimeError):
            run_cooperative(factory,(stop,),Event())
        stop.set.assert_called_once()

    def test_invalid_interval(self):
        for value in (0,-1,2):
            with self.assertRaises(ValueError):
                run_cooperative(Mock(),(),Event(),value)
