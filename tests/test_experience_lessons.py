import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from experience_store import ExperienceStore
from experience_lessons import ExperienceLessons

class LessonTests(unittest.TestCase):
    def test_quarantine_review_and_invalidation(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"memory.db")
            store=ExperienceStore(m); lessons=ExperienceLessons(m); s="T1:U1"
            e,_=store.record(s,source="sentinel",event_ref="a"*64,kind="ci_repair",outcome="success",enabled=True)
            with self.assertRaises(ValueError):
                lessons.propose(s,e)
            with self.assertRaises(ValueError):
                lessons.propose("T1:U2",e,enabled=True)
            ident,created=lessons.propose(s,e,enabled=True)
            self.assertTrue(created)
            self.assertEqual(lessons.propose(s,e,enabled=True),(ident,False))
            self.assertEqual(lessons.inventory(s)[0]["state"],"quarantined")
            self.assertEqual(lessons.inventory("T1:U2"),[])
            with self.assertRaises(ValueError):
                lessons.review(s,ident,"U2","approved",confirm=True)
            with self.assertRaises(ValueError):
                lessons.review(s,ident,"U1","approved")
            self.assertTrue(lessons.review(s,ident,"U1","approved",confirm=True))
            self.assertFalse(lessons.review(s,ident,"U1","rejected",confirm=True))
            self.assertEqual(lessons.inventory(s)[0]["state"],"approved")
            self.assertEqual(m.count(s),0)
            self.assertTrue(store.remove(s,e,confirm=True))
            self.assertEqual(lessons.inventory(s),[])

    def test_revision_and_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"memory.db")
            store=ExperienceStore(m); lessons=ExperienceLessons(m); s="T1:U1"
            e,_=store.record(s,source="phrex",event_ref="b"*64,kind="diagnostic",outcome="unknown",enabled=True)
            with self.assertRaises(ValueError):
                lessons.propose(s,e,enabled=True)
            e,_=store.record(s,source="phrex",event_ref="c"*64,kind="diagnostic",outcome="failure",enabled=True)
            ident,_=lessons.propose(s,e,enabled=True)
            with m._db() as db:
                db.execute("UPDATE experience_lessons SET lesson='tampered' WHERE id=?",(ident,))
            self.assertEqual(lessons.inventory(s),[])
            with self.assertRaises(ValueError):
                lessons.review(s,ident,"U1","approved",confirm=True)
            with m._db() as db:
                db.execute("UPDATE operational_experiences SET outcome='success' WHERE id=?",(e,))
            new,_=lessons.propose(s,e,enabled=True)
            self.assertNotEqual(ident,new)
            self.assertTrue(lessons.review(s,new,"U1","rejected",confirm=True))
            self.assertEqual(lessons.inventory(s)[0]["state"],"rejected")
