import unittest
from standalone_capabilities import COMMANDS,resolve,available
from standalone_identity import Principal,Realm,Capability,Grant,Authorization

class StandaloneCapabilityTests(unittest.TestCase):
    def test_exact_syntax(self):
        self.assertEqual(resolve("")[0].action,"help")
        self.assertEqual(resolve("STATUS Alpha")[1],("alpha",))
        for cmd in ("status *","status ../x","status ..","status a b","tasks","teach DNS","help extra","status\n","x"*257,None):
            self.assertIsNone(resolve(cmd))
        self.assertEqual(set(COMMANDS), {"help", "capabilities", "status", "builds", "progress", "digest", "alerts", "approvals", "security", "runtime-health", "cloud-verify", "cloud-result"})
        self.assertEqual(resolve("runtime-health")[0].capability, Capability.RUNTIME_DIAGNOSTICS)
        self.assertIsNone(resolve("runtime-health extra"))
        self.assertEqual(resolve("cloud-verify")[0].capability, Capability.CLIENT_CLOUD_VERIFY)
        self.assertIsNone(resolve("cloud-verify hello"))
        with self.assertRaises(TypeError):
            COMMANDS["new"]=None

    def test_mode_and_permission_intersection(self):
        p=Principal(Realm.LOCAL,"machine","user")
        a=Authorization([Grant(p,Capability.CATALOG),Grant(p,Capability.PROJECT)])
        self.assertEqual(tuple(s.action for s in available(a,p)),("help","capabilities"))
        self.assertEqual(len(available(a,p,connected=True)),9)
        self.assertNotIn("runtime-health", tuple(s.action for s in available(a,p,connected=True)))
        diagnostics=Authorization([Grant(p,Capability.RUNTIME_DIAGNOSTICS)])
        self.assertEqual(tuple(s.action for s in available(diagnostics,p)), ("runtime-health",))
        self.assertEqual(available(Authorization(),p,connected=True),())
        b=Authorization([Grant(p,Capability.CATALOG)])
        self.assertEqual(len(available(b,p,connected=True)),2)
        with self.assertRaises(ValueError):
            available(a,p,connected=1)

    def test_no_cross_realm_availability(self):
        p=Principal(Realm.LOCAL,"machine","user")
        a=Authorization([Grant(p,Capability.PROJECT)])
        other=Principal(Realm.SLACK,"machine","user")
        self.assertEqual(available(a,other,connected=True),())
