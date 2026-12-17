import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from neural_nexus import NeuralNexus
from knowledge_vectors import KnowledgeVectors
from nexus_semantic import semantic_proposals
from unittest.mock import patch

class FixtureEmbedder:
    model="all-minilm:latest"
    def __init__(self,values):
        self.values=values
    def embed(self,text):
        return self.values

class SemanticTests(unittest.TestCase):
    def test_cached_scope_rank_and_invalidation(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            a,b,c=[m.teach(s,"U1",name,"Fixture") for name in ("Kernel","Driver","Cooking")]
            other=m.teach("T1:U2","U2","Private","Fixture")
            v=KnowledgeVectors(m)
            for scope,node,values in [(s,a,[1,0]),(s,b,[0.9,0.1]),(s,c,[0,1]),("T1:U2",other,[1,0])]:
                self.assertTrue(v.index(scope,node,FixtureEmbedder(values)))
            def run(scope=s,**kw):
                return semantic_proposals(m,scope,a,"all-minilm:latest",enabled=True,**kw)
            with patch("local_embeddings.LocalEmbeddings.embed",side_effect=AssertionError("Network call forbidden")):
                self.assertEqual(semantic_proposals(m,s,a,"all-minilm:latest")["status"],"disabled")
                self.assertEqual(run("T1:U2")["status"],"unavailable")
                result=run()
                self.assertEqual([p["id"] for p in result["proposals"]],[b])
                self.assertGreater(result["proposals"][0]["score"],0.9)
                self.assertEqual(result["proposals"][0]["status"],"unconfirmed_semantic_proposal")
                g=NeuralNexus(m)
                self.assertEqual(g.neighbors(s,a),[])
                g.link(s,a,b,"related_to",confirm=True)
                self.assertEqual(run()["proposals"],[])
                m.correct(s,"U1",a,"Revision")
                self.assertEqual(run()["status"],"root_vector_unavailable")
                with self.assertRaises(ValueError):
                    semantic_proposals(m,s,a,"cloud-model",enabled=True)
                with self.assertRaises(ValueError):
                    run(threshold=float("nan"))

    def test_invalid_cached_vectors(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            a=m.teach(s,"U1","A","Fixture")
            b=m.teach(s,"U1","B","Fixture")
            v=KnowledgeVectors(m)
            v.index(s,a,FixtureEmbedder([1,0]))
            v.index(s,b,FixtureEmbedder([1,0]))
            with m._db() as db:
                db.execute("UPDATE knowledge_vectors SET vector=? WHERE entry_id=?",(b"bad",b))
            result=semantic_proposals(m,s,a,"all-minilm:latest",enabled=True)
            self.assertEqual(result["invalid_vectors"],1)
            self.assertEqual(result["proposals"],[])
