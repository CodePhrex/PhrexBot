import unittest
from standalone_commands import CommandResult
from standalone_runtime_presentation import diagnostic_rows

class RuntimePresentationTests(unittest.TestCase):
    def test_snapshot_colors_and_limitations(self):
        r=CommandResult("ok","PHREX | Runtime diagnostics","neutral",
            "Production runtime: responsive\nNeural Core inventory: available\nNeural Cloud configuration: configured\nSentinel worker: unknown\nSnapshot only; inference and end-to-end readiness not established.")
        rows=diagnostic_rows(r)
        self.assertIn(("SUCCESS","│ Production runtime: responsive"),rows)
        self.assertIn(("PHREX","│ Neural Cloud configuration: configured"),rows)
        self.assertIn(("WARNING","│ Sentinel worker: unknown"),rows)
        self.assertIn(("SYSTEM","Snapshot only; inference and end-to-end readiness not established."),rows)
    def test_denied(self):
        rows=diagnostic_rows(CommandResult("denied","Diagnostics","warning","Access denied"))
        self.assertEqual(rows[0],("WARNING","│ Production diagnostics: denied"))
        self.assertFalse(any(role=="SUCCESS" for role,_ in rows))
