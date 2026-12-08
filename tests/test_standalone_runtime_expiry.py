import unittest
from standalone_runtime_diagnostics import runtime_health
from standalone_runtime_presentation import diagnostic_rows
from standalone_runtime_transport import diagnostic_transport
from standalone_runtime_credentials import issue,parse_descriptor
from standalone_cli import connected

class ExpiryTelemetryTests(unittest.TestCase):
    def snapshot(self):
        return dict(runtime="responsive",local_model="available",cloud="unknown",sentinel="unknown")
    def test_format_and_warning(self):
        result=runtime_health(self.snapshot,remaining=lambda:299)
        self.assertIn(("WARNING","│ Credential remaining at snapshot: 4m 59s"),diagnostic_rows(result))
    def test_invalid_telemetry_sanitized(self):
        result=runtime_health(self.snapshot,remaining=lambda:"private")
        self.assertIn("Credential remaining at snapshot: unknown",result.text)
        self.assertNotIn("private",result.text)
    def test_expiry_during_probe_denied(self):
        now=[1000]
        secrets=[]
        clock=lambda:now[0]
        descriptor=issue(deliver=secrets.append,clock=clock,lifetime=10)
        def snapshot():
            now[0]=1010
            return self.snapshot()
        with diagnostic_transport(credential=parse_descriptor(descriptor,clock=clock),snapshot=snapshot,clock=clock) as port:
            result=connected("runtime-health",port,secrets[0])
            self.assertEqual(result.status,"denied")
            self.assertNotIn("Credential remaining",result.text)
