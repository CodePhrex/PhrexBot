import unittest
from threading import Event
from unittest.mock import Mock
from execution_registry import ExecutionRegistry
from shutdown_controller import drain, run_controlled, DrainTimeout

class ShutdownControllerTests(unittest.TestCase):
    def test_idle_drain(self):
        registry=ExecutionRegistry()
        drain(registry)
        with self.assertRaises(RuntimeError):
            registry.register("new","team","user")

    def test_timeout_does_not_claim_completion(self):
        registry=ExecutionRegistry()
        registry.register("active","team","user")
        times=iter([0,0,1])
        with self.assertRaises(DrainTimeout):
            drain(registry,1,clock=lambda:next(times),pause=lambda _:None)
        self.assertEqual(registry.active_count(),1)
        self.assertTrue(registry.inspect("active","team","user")["cancel_requested"])

    def test_drain_observes_completion(self):
        registry=ExecutionRegistry()
        registry.register("active","team","user")
        drain(registry,1,clock=lambda:0,pause=lambda _:registry.transition("active","cancelled"))
        self.assertEqual(registry.active_count(),0)

    def test_signal_closes_admission_before_socket_close(self):
        registry=ExecutionRegistry()
        requested=Event()
        handler,stop=Mock(),Mock()
        handler.connect.side_effect=requested.set
        def verify_closed():
            with self.assertRaises(RuntimeError):
                registry.register("new","team","user")
        handler.close.side_effect=verify_closed
        run_controlled(lambda:handler,(stop,),requested,registry)
        handler.close.assert_called_once()
        stop.set.assert_called_once()

    def test_invalid_budget(self):
        for value in (0,-1,16):
            with self.assertRaises(ValueError):
                drain(ExecutionRegistry(),value)
