import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from experience_store import ExperienceStore
from experience_lessons import ExperienceLessons
from experience_retrieval import retrieve_experiences

class RetrievalTests(unittest.TestCase):
    def test_review_scope_dedup_and_invalidation(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"memory.db")
            store=ExperienceStore(m); lessons=ExperienceLessons(m); s="T1:U1"
            ids=[]
            for i,outcome in enumerate(("success","success","blocked","failure")):
                e,_=store.record(s,source="sentinel",event_ref="%064x"%i,kind="ci_repair",outcome=outcome,enabled=True)
                l,_=lessons.propose(s,e,enabled=True)
                ids.append((e,l))
                if i<2:
                    lessons.review(s,l,"U1","approved",confirm=True)
                elif i==3:
                    lessons.review(s,l,"U1","rejected",confirm=True)
            self.assertEqual(retrieve_experiences(m,s,"repair")["status"],"disabled")
            r=retrieve_experiences(m,s,"CI recovery repair",enabled=True)
            self.assertEqual(len(r["lessons"]),1)
            self.assertEqual(r["lessons"][0]["outcome"],"success")
            self.assertEqual(r["verification"],"recorded_observations_only")
            self.assertEqual(retrieve_experiences(m,"T1:U2","CI recovery",enabled=True)["lessons"],[])
            self.assertEqual(retrieve_experiences(m,s,"unrelated astronomy",enabled=True)["lessons"],[])
            store.remove(s,ids[0][0],confirm=True)
            with m._db() as db:
                db.execute("UPDATE experience_lessons SET revision='bad' WHERE id=?",(ids[1][1],))
            self.assertEqual(retrieve_experiences(m,s,"CI recovery repair",enabled=True)["lessons"],[])
            self.assertEqual(m.count(s),0)
            for query in ("","x"*513,"bad\nquery"):
                with self.assertRaises(ValueError):
                    retrieve_experiences(m,s,query,enabled=True)
            with self.assertRaises(ValueError):
                retrieve_experiences(m,s,"repair",enabled=True,budget=1)
