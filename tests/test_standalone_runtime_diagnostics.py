import unittest
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_dispatch import Dispatcher

class RuntimeDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.principal = Principal(Realm.CLIENT, "test", "session")
        self.snapshot = dict(runtime="responsive", local_model="available",
                             cloud="disabled", sentinel="unknown")
        self.calls = 0

    def read(self):
        self.calls += 1
        return self.snapshot

    def dispatcher(self, *caps, adapter=True):
        return Dispatcher(Authorization(Grant(self.principal, cap) for cap in caps),
                          runtime_snapshot=self.read if adapter else None)

    def test_project_grant_not_production(self):
        result = self.dispatcher(Capability.PROJECT, Capability.CATALOG).execute(self.principal, "runtime-health")
        self.assertEqual(result.status, "denied")
        self.assertEqual(self.calls, 0)

    def test_explicit_grant(self):
        result = self.dispatcher(Capability.RUNTIME_DIAGNOSTICS).execute(self.principal, "runtime-health")
        self.assertEqual(result.status, "ok")
        self.assertIn("Production runtime: responsive", result.text)
        self.assertIn("readiness not established", result.text)

    def test_missing_adapter(self):
        self.assertEqual(self.dispatcher(Capability.RUNTIME_DIAGNOSTICS, adapter=False)
                         .execute(self.principal, "runtime-health").status, "unavailable")

    def test_unknown_fields_rejected(self):
        self.snapshot["secret"] = "private value"
        result = self.dispatcher(Capability.RUNTIME_DIAGNOSTICS).execute(self.principal, "runtime-health")
        self.assertEqual(result.status, "unavailable")
        self.assertNotIn("private value", result.text)

    def test_invalid_value_rejected(self):
        self.snapshot["runtime"] = "private value"
        result = self.dispatcher(Capability.RUNTIME_DIAGNOSTICS).execute(self.principal, "runtime-health")
        self.assertEqual(result.status, "unavailable")
        self.assertNotIn("private value", result.text)

    def test_other_identity_denied(self):
        other = Principal(Realm.CLIENT, "test", "other")
        self.assertEqual(self.dispatcher(Capability.RUNTIME_DIAGNOSTICS)
                         .execute(other, "runtime-health").status, "denied")
        self.assertEqual(self.calls, 0)
