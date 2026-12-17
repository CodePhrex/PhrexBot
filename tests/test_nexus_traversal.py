import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from neural_nexus import NeuralNexus
from nexus_traversal import explore

class TraversalTests(unittest.TestCase):
    def test_cycle_bounds_scope_and_invalidation(self):
        with tempfile.TemporaryDirectory() as folder:
            m=NeuralMemory(Path(folder)/"test.db")
            scope="T1:U1"
            a,b,c,d=[m.teach(scope,"U1",s,"Fixture") for s in "ABCD"]
            other=m.teach("T1:U2","U2","Private","Fixture")
            g=NeuralNexus(m)
            for x,y in [(a,b),(b,c),(c,a),(c,d)]:
                g.link(scope,x,y,"supports",confirm=True)
            r=explore(m,scope,a,depth=1)
            self.assertEqual({n["id"] for n in r["nodes"]},{a,b,c})
            r=explore(m,scope,a,depth=2)
            self.assertEqual({n["id"]:n["distance"] for n in r["nodes"]},{a:0,b:1,c:1,d:2})
            self.assertEqual(len(r["edges"]),4)
            self.assertNotIn(other,{n["id"] for n in r["nodes"]})
            r=explore(m,scope,a,limit=2)
            self.assertEqual(len(r["nodes"]),2)
            self.assertTrue(r["truncated"])
            self.assertIsNone(explore(m,"T1:U2",a))
            m.correct(scope,"U1",c,"Revised")
            self.assertEqual({n["id"] for n in explore(m,scope,a)["nodes"]},{a,b})
            with self.assertRaises(ValueError):
                explore(m,scope,a,depth=4)
            with self.assertRaises(ValueError):
                explore(m,scope,a,limit=True)
