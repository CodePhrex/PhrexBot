import unittest
from standalone_runtime_host import make_snapshot
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_dispatch import Dispatcher

class RuntimeHostTests(unittest.TestCase):
    def test_observed_snapshot(self):
        seen=[]
        snapshot=make_snapshot(model="test:latest", cloud_state=lambda:"configured",
                               sentinel_state=lambda:"running",
                               probe=lambda m:seen.append(m) or {"state":"model_listed"})
        p=Principal(Realm.CLIENT,"test","session")
        d=Dispatcher(Authorization([Grant(p,Capability.RUNTIME_DIAGNOSTICS)]),
                     runtime_snapshot=snapshot)
        result=d.execute(p,"runtime-health")
        self.assertEqual(result.status,"ok")
        self.assertIn("Sentinel worker: running",result.text)
        self.assertEqual(seen,["test:latest"])

    def test_probe_failure_is_unknown(self):
        def fail(*args):
            raise RuntimeError("private detail")
        snapshot=make_snapshot(model="test",cloud_state=fail,sentinel_state=fail,probe=fail)
        self.assertEqual(snapshot(),dict(runtime="responsive",local_model="unknown",
                                        cloud="unknown",sentinel="unknown"))

    def test_disabled_model_does_not_probe(self):
        def fail(*args):
            self.fail("Probe should not be called")
        snapshot=make_snapshot(model="",cloud_state=lambda:"disabled",
                               sentinel_state=lambda:"unknown",probe=fail)
        self.assertEqual(snapshot()["local_model"],"disabled")

    def test_reject_arbitrary_values(self):
        snapshot=make_snapshot(model="test",cloud_state=lambda:"secret",
                               sentinel_state=lambda:True,probe=lambda m:{"state":"model_missing"})
        result=snapshot()
        self.assertEqual(result["local_model"],"missing")
        self.assertEqual(result["cloud"],"unknown")
        self.assertEqual(result["sentinel"],"unknown")
