import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from neural_nexus import NeuralNexus

class NexusTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.memory=NeuralMemory(Path(folder.name)/"test.db")
        self.scope="T1:U1"
        self.a=self.memory.teach(self.scope,"U1","Kernel","Kernel fixture")
        self.b=self.memory.teach(self.scope,"U1","Driver","Driver fixture")
        self.other=self.memory.teach("T1:U2","U2","Private","Other fixture")
        self.graph=NeuralNexus(self.memory)

    def test_confirmation_scope_and_duplicates(self):
        for a,b,rel,confirmed in [(self.a,self.b,"related_to",False),(self.a,self.other,"related_to",True),(self.a,self.a,"supports",True),(self.a,self.b,"invented",True)]:
            with self.assertRaises(ValueError):
                self.graph.link(self.scope,a,b,rel,confirm=confirmed)
        edge,created=self.graph.link(self.scope,self.a,self.b,"related_to",confirm=True)
        self.assertTrue(created)
        self.assertEqual(self.graph.link(self.scope,self.b,self.a,"related_to",confirm=True),(edge,False))
        self.assertEqual(self.graph.neighbors(self.scope,self.a)[0]["id"],edge)
        self.assertEqual(NeuralNexus(self.memory).neighbors(self.scope,self.b)[0]["id"],edge)
        self.assertEqual(self.graph.neighbors("T1:U2",self.a),[])
        self.assertFalse(self.graph.unlink("T1:U2",edge,confirm=True))
        self.assertTrue(self.graph.unlink(self.scope,edge,confirm=True))

    def test_invalidation(self):
        self.graph.link(self.scope,self.a,self.b,"supports",confirm=True)
        self.memory.correct(self.scope,"U1",self.a,"Revised fixture")
        self.assertEqual(self.graph.neighbors(self.scope,self.b),[])
        self.graph.link(self.scope,self.a,self.b,"contradicts",confirm=True)
        self.memory.forget(self.scope,self.b)
        self.assertEqual(self.graph.neighbors(self.scope,self.a),[])
        with self.memory._db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM nexus_edges").fetchone()[0],0)
