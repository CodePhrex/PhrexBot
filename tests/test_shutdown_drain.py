import unittest
from execution_registry import ExecutionRegistry
from execution_deadline import check_deadline, ExecutionCancelled

class ShutdownDrainTests(unittest.TestCase):
    def test_admission_closes(self):
        registry=ExecutionRegistry()
        registry.begin_shutdown()
        with self.assertRaises(RuntimeError):
            registry.register("new","team","user")
        self.assertEqual(registry.active_count(),0)

    def test_active_requests_cancelled(self):
        registry=ExecutionRegistry()
        for key in ("queued","executing","generating","done"):
            registry.register(key,"team","user")
        for key in ("executing","generating","done"):
            registry.transition(key,"executing")
        registry.transition("generating","generating")
        registry.transition("done","completed")
        registry.begin_shutdown()
        self.assertEqual(registry.active_count(),3)
        for key in ("queued","executing","generating"):
            with self.assertRaises(ExecutionCancelled):
                check_deadline(registry.inspect(key,"team","user"))
        self.assertFalse(registry.inspect("done","team","user")["cancel_requested"])

    def test_drain_tracks_actual_transitions(self):
        registry=ExecutionRegistry()
        registry.register("request","team","user")
        registry.begin_shutdown()
        registry.begin_shutdown()
        self.assertEqual(registry.active_count(),1)
        registry.transition("request","cancelled")
        self.assertEqual(registry.active_count(),0)

    def test_ownership_preserved(self):
        registry=ExecutionRegistry()
        registry.register("request","team","user")
        registry.begin_shutdown()
        with self.assertRaises(PermissionError):
            registry.inspect("request","team","other")
