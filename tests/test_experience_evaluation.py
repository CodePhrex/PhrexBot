import unittest,tempfile
from pathlib import Path
from neural_memory import NeuralMemory
from experience_store import ExperienceStore
from experience_lessons import ExperienceLessons
from experience_evaluation import evaluate_experiences

class EvaluationTests(unittest.TestCase):
    def test_coverage_scope_and_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"memory.db")
            store=ExperienceStore(m); lessons=ExperienceLessons(m); s="T1:U1"
            for i,outcome in enumerate(("success","failure","blocked","unknown","success")):
                e,_=store.record(s,source="sentinel",event_ref=("%064x"%i),kind="ci_repair",outcome=outcome,enabled=True)
                if i in (0,1,4):
                    lesson,_=lessons.propose(s,e,enabled=True)
                    if i==0:
                        lessons.review(s,lesson,"U1","approved",confirm=True)
                    if i==1:
                        lessons.review(s,lesson,"U1","rejected",confirm=True)
                    if i==4:
                        with m._db() as db:
                            db.execute("UPDATE experience_lessons SET lesson='tampered' WHERE id=?",(lesson,))
            self.assertEqual(evaluate_experiences(m,s)["status"],"disabled")
            result=evaluate_experiences(m,s,enabled=True)
            self.assertEqual(result["eligible"],4)
            self.assertEqual(result["examined"],5)
            self.assertEqual(result["reviewed"],2)
            self.assertEqual(result["review_coverage_percent"],50.0)
            self.assertEqual(result["approved_coverage_percent"],25.0)
            self.assertEqual(result["lesson_states"]["invalid"],1)
            self.assertEqual(result["lesson_states"]["not_proposed"],1)
            self.assertEqual(result["outcomes"]["success"],2)
            self.assertEqual(result["verification"],"recorded_observations_only")
            self.assertTrue(evaluate_experiences(m,s,enabled=True,limit=1)["truncated"])
            empty=evaluate_experiences(m,"T1:U2",enabled=True)
            self.assertEqual(empty["examined"],0)
            self.assertIsNone(empty["review_coverage_percent"])
            self.assertEqual(m.count(s),0)
            with self.assertRaises(ValueError):
                evaluate_experiences(m,s,enabled=True,limit=True)
