import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from neural_nexus import NeuralNexus
from nexus_provenance import NexusProvenance

class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.m=NeuralMemory(Path(folder.name)/"test.db")
        self.scope="T1:U1"
        self.a,self.b,self.c=[self.m.teach(self.scope,"U1",s,s+" fixture") for s in ("Kernel","Driver","Reference")]
        self.other=self.m.teach("T1:U2","U2","Private","Other fixture")
        self.g=NeuralNexus(self.m)
        self.edge,_=self.g.link(self.scope,self.a,self.b,"supports",confirm=True)
        self.p=NexusProvenance(self.m)

    def test_attach_scope_and_lifecycle(self):
        self.assertEqual(self.p.inspect(self.scope,self.edge)["status"],"asserted_without_attached_evidence")
        for item,actor,confirmed in [(self.c,"U1",False),(self.c,"U2",True),(self.other,"U1",True),(self.a,"U1",True)]:
            with self.assertRaises(ValueError):
                self.p.attach(self.scope,self.edge,item,actor=actor,confirm=confirmed)
        self.assertTrue(self.p.attach(self.scope,self.edge,self.c,actor="U1",confirm=True))
        self.assertFalse(self.p.attach(self.scope,self.edge,self.c,actor="U1",confirm=True))
        result=NexusProvenance(self.m).inspect(self.scope,self.edge)
        self.assertEqual(result["status"],"asserted_with_attached_evidence")
        self.assertEqual(result["evidence"][0]["attached_by"],"U1")
        self.assertIsNone(self.p.inspect("T1:U2",self.edge))
        self.assertFalse(self.p.detach("T1:U2",self.edge,self.c,confirm=True))
        self.m.correct(self.scope,"U1",self.c,"New reference")
        self.assertEqual(self.p.inspect(self.scope,self.edge)["status"],"asserted_without_attached_evidence")
        self.p.attach(self.scope,self.edge,self.c,actor="U1",confirm=True)
        self.m.forget(self.scope,self.c)
        self.assertEqual(self.p.inspect(self.scope,self.edge)["evidence"],[])

    def test_detach_and_edge_cleanup(self):
        self.p.attach(self.scope,self.edge,self.c,actor="U1",confirm=True)
        with self.assertRaises(ValueError):
            self.p.detach(self.scope,self.edge,self.c)
        self.assertTrue(self.p.detach(self.scope,self.edge,self.c,confirm=True))
        self.p.attach(self.scope,self.edge,self.c,actor="U1",confirm=True)
        self.g.unlink(self.scope,self.edge,confirm=True)
        self.assertIsNone(self.p.inspect(self.scope,self.edge))
        with self.m._db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM nexus_evidence").fetchone()[0],0)

    def test_capacity(self):
        for i in range(10):
            item=self.m.teach(self.scope,"U1",str(i),"Fixture")
            self.p.attach(self.scope,self.edge,item,actor="U1",confirm=True)
        with self.assertRaises(ValueError):
            self.p.attach(self.scope,self.edge,self.c,actor="U1",confirm=True)
        self.assertEqual(len(self.p.inspect(self.scope,self.edge)["evidence"]),10)
