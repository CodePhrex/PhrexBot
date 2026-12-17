import unittest
from concurrent.futures import ThreadPoolExecutor
from gateway_audit import GatewayAudit,RequestBudget
from standalone_identity import Principal,Realm

class GatewayAuditTests(unittest.TestCase):
    def test_bounded_and_redacted(self):
        p=Principal(Realm.CLIENT,"gateway","cli")
        a=GatewayAudit(2)
        a.record("a"*32,p,"status secret-alias","ok",12)
        self.assertNotIn("secret-alias",repr(a.snapshot()))
        a.record("b"*32,p,"teach secret-content","invalid",0)
        a.record("c"*32,p,"help","ok",2)
        events=a.snapshot()
        self.assertEqual(len(events),2)
        self.assertEqual(events[0].action,"unknown")
        self.assertNotIn("secret-content",repr(events))
        self.assertEqual(events[1].identity,p.key)
        self.assertTrue(events[1].timestamp.endswith("+00:00"))

    def test_invalid_records(self):
        p=Principal(Realm.CLIENT,"gateway","cli")
        a=GatewayAudit()
        for args in (("x",p,"help","ok",0),("a"*32,None,"help","ok",0),
                     ("a"*32,p,"help","secret",0),("a"*32,p,"help","ok",-1)):
            with self.assertRaises(ValueError):
                a.record(*args)
        self.assertEqual(a.snapshot(),())

    def test_sliding_window(self):
        now=[100]
        budget=RequestBudget(2,60,clock=lambda:now[0])
        self.assertTrue(budget.admit())
        self.assertTrue(budget.admit())
        self.assertFalse(budget.admit())
        now[0]=159
        self.assertFalse(budget.admit())
        now[0]=160
        self.assertTrue(budget.admit())

    def test_atomic_admission(self):
        budget=RequestBudget(10,60,clock=lambda:100)
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(lambda _:budget.admit(),range(100))),10)
