import unittest
from unittest.mock import Mock
from resource_audit import ResourceAudit, sample
from audit_categories import categories
from audit_viewer import render

class ResourceAuditTests(unittest.TestCase):
    def test_numeric_samples_only(self):
        metrics = Mock()
        metrics.cpu_percent.return_value = 42.123
        metrics.virtual_memory.return_value.percent = float("nan")
        metrics.disk_usage.side_effect = OSError("private path")
        self.assertEqual(sample(metrics, "."), {"cpu_percent":42.1})

    def test_pressure_and_recovery(self):
        rows = []
        audit = ResourceAudit(rows.append)
        for t in (0,60,120):
            audit.observe({"cpu_percent":90,"memory_percent":40,"storage_percent":50}, t)
        for t in (180,240,300):
            audit.observe({"cpu_percent":40,"memory_percent":40,"storage_percent":50}, t)
        alerts = [r for r in rows if r["event"] in ("resource_warning","resource_recovered")]
        self.assertEqual([r["event"] for r in alerts], ["resource_warning","resource_recovered"])
        self.assertEqual(alerts[0]["resource"], "CPU")
        self.assertEqual(alerts[0]["utilization_percent"], 90)
        self.assertTrue(all(r["actor_id"] is None and r["role"] == "system" for r in rows))
        self.assertIn("utilization_percent=90", render(alerts[0],utc=True))
        self.assertEqual(categories("resource_warning"), ("performance","errors"))
        self.assertEqual(categories("resource_sample"), ("performance",))

    def test_partial_and_restored_sampling(self):
        rows = []
        audit = ResourceAudit(rows.append)
        audit.observe({"cpu_percent":20,"hostname":"SECRET"}, 0)
        audit.observe({"cpu_percent":21},60)
        audit.observe({"cpu_percent":20,"memory_percent":25,"storage_percent":30},120)
        events = [r["event"] for r in rows]
        self.assertEqual(events.count("resource_sample_failed"),1)
        self.assertEqual(events.count("resource_sampling_recovered"),1)
        self.assertNotIn("SECRET",str(rows))
