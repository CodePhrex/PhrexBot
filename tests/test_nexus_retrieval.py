import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from neural_nexus import NeuralNexus
from nexus_provenance import NexusProvenance
from nexus_retrieval import retrieve

class GraphRetrievalTests(unittest.TestCase):
    def test_graph_and_evidence_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            a=m.teach(s,"U1","Kernel","Unique kernel fixture")
            b=m.teach(s,"U1","Drivers","Hardware interfaces")
            c=m.teach(s,"U1","Hardware","Devices and buses")
            e=m.teach(s,"U1","Reference","Independent fixture")
            m.teach("T1:U2","U2","Kernel","Private kernel fixture")
            g=NeuralNexus(m)
            edge,_=g.link(s,a,b,"related_to",confirm=True)
            g.link(s,b,c,"depends_on",confirm=True)
            p=NexusProvenance(m)
            p.attach(s,edge,e,actor="U1",confirm=True)
            self.assertEqual(retrieve(m,s,"kernel")["status"],"disabled")
            r=retrieve(m,s,"kernel",enabled=True)
            self.assertEqual({x["id"]:x["kind"] for x in r["records"]},{a:"lexical",b:"graph",c:"graph",e:"attached_evidence"})
            self.assertTrue(any(e in link["evidence_ids"] for link in r["connections"]))
            self.assertEqual({x["id"] for x in retrieve(m,s,"kernel",enabled=True,depth=1)["records"]},{a,b,e})
            small=retrieve(m,s,"kernel",enabled=True,limit=1,budget=5)
            self.assertEqual(len(small["records"]),1)
            self.assertLessEqual(sum(len(x["content"]) for x in small["records"]),5)
            self.assertTrue(small["truncated"])
            self.assertEqual(small["connections"],[])
            m.correct(s,"U1",e,"Updated reference")
            self.assertNotIn(e,{x["id"] for x in retrieve(m,s,"kernel",enabled=True)["records"]})
            m.forget(s,b)
            self.assertEqual([x["id"] for x in retrieve(m,s,"kernel",enabled=True)["records"]],[a])
            self.assertEqual(retrieve(m,s,"absentterm",enabled=True)["records"],[])
            with self.assertRaises(ValueError):
                retrieve(m,s,"kernel",enabled=True,depth=4)
