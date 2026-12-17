import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from neural_nexus import NeuralNexus
from nexus_discovery import discover

class DiscoveryTests(unittest.TestCase):
    def test_scoped_ranked_proposals_no_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            a=m.teach(s,"U1","Linux kernel","Linux kernel memory driver")
            b=m.teach(s,"U1","Linux driver","Linux kernel memory driver")
            c=m.teach(s,"U1","Linux storage","Linux kernel filesystem disk")
            m.teach(s,"U1","Cooking","tomatoes basil pasta")
            m.teach("T1:U2","U2","Linux kernel","Linux kernel memory driver")
            r=discover(m,s,a)
            self.assertEqual([p["id"] for p in r["proposals"]],[b,c])
            self.assertEqual(r["proposals"][0]["status"],"unconfirmed_lexical_proposal")
            g=NeuralNexus(m)
            self.assertEqual(g.neighbors(s,a),[])
            self.assertIsNone(discover(m,"T1:U2",a))
            g.link(s,a,b,"related_to",confirm=True)
            self.assertEqual([p["id"] for p in discover(m,s,a)["proposals"]],[c])
            m.correct(s,"U1",c,"cooking tomatoes")
            # Subject still shares Linux, but not a second term.
            self.assertEqual(discover(m,s,a)["proposals"],[])
            with self.assertRaises(ValueError):
                discover(m,s,a,limit=21)

    def test_window_and_limit(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            a=m.teach(s,"U1","Linux kernel","Linux kernel")
            for i in range(201):
                m.teach(s,"U1","Linux kernel",str(i))
            r=discover(m,s,a,limit=2)
            self.assertEqual(r["examined"],200)
            self.assertTrue(r["window_truncated"])
            self.assertEqual(len(r["proposals"]),2)
