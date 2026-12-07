import json
import unittest
from contextlib import ExitStack, contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from standalone_runtime_registration import register_diagnostics
from standalone_runtime_credentials import issue

class RuntimeRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.audit = Mock()
        self.events = []
        self.env = {"PHREX_RUNTIME_DIAGNOSTICS_ENABLED":"true",
                    "PHREX_RUNTIME_DIAGNOSTICS_PORT":"18782",
                    "PHREX_RUNTIME_DIAGNOSTICS_DESCRIPTOR":json.dumps(issue(deliver=lambda _:None,clock=lambda:1000))}
    @contextmanager
    def transport(self, **kw):
        self.events.append(kw)
        try:
            yield kw["port"]
        finally:
            self.events.append("closed")
    def register(self, stack):
        return register_diagnostics(stack,env=self.env,model="test",router=SimpleNamespace(cloud=object()),
                                    audit=self.audit,transport=self.transport,
                                    probe=lambda _:{"state":"model_listed"},clock=lambda:1000)
    def test_disabled(self):
        self.env.clear()
        with ExitStack() as stack:
            self.assertIsNone(self.register(stack))
        self.assertEqual(self.events,[])
    def test_registration_and_cleanup(self):
        with ExitStack() as stack:
            self.assertEqual(self.register(stack),18782)
            self.assertEqual(self.events[0]["snapshot"](),
                             dict(runtime="responsive",local_model="available",cloud="configured",sentinel="unknown"))
        self.assertEqual(self.events[-1],"closed")
    def test_invalid_descriptor(self):
        self.env["PHREX_RUNTIME_DIAGNOSTICS_DESCRIPTOR"]='{"secret":"private"}'
        with ExitStack() as stack:
            self.assertIsNone(self.register(stack))
        self.assertEqual(self.events,[])
        self.audit.warning.assert_called_once_with("Production diagnostic transport unavailable")
    def test_invalid_port(self):
        self.env["PHREX_RUNTIME_DIAGNOSTICS_PORT"]="0"
        with ExitStack() as stack:
            self.assertIsNone(self.register(stack))
        self.assertEqual(self.events,[])
