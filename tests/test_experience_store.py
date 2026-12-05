import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from experience_store import ExperienceStore

class ExperienceTests(unittest.TestCase):
    def test_lifecycle_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            store=ExperienceStore(m)
            s="T1:U1"
            event=dict(source="sentinel",event_ref="a"*32,kind="ci_repair",outcome="success",duration_ms=100)
            with self.assertRaises(ValueError):
                store.record(s,**event)
            ident,created=store.record(s,enabled=True,**event)
            self.assertTrue(created)
            self.assertEqual(store.record(s,enabled=True,**event),(ident,False))
            with self.assertRaises(ValueError):
                store.record(s,enabled=True,**dict(event,outcome="failure"))
            self.assertEqual(ExperienceStore(m).inventory(s)[0]["id"],ident)
            self.assertEqual(store.inventory("T1:U2"),[])
            self.assertEqual(m.count(s),0)
            self.assertFalse(store.remove("T1:U2",ident,confirm=True))
            with self.assertRaises(ValueError):
                store.remove(s,ident)
            self.assertTrue(store.remove(s,ident,confirm=True))
            self.assertEqual(store.inventory(s),[])

    def test_input_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            store=ExperienceStore(NeuralMemory(Path(d)/"test.db"))
            event=dict(source="sentinel",event_ref="b"*64,kind="ci_incident",outcome="blocked")
            for invalid in [dict(source="external"),dict(event_ref="raw log secret"),dict(kind="arbitrary"),dict(outcome="verified"),dict(duration_ms=True),dict(duration_ms=-1),dict(duration_ms=86400001)]:
                with self.assertRaises(ValueError):
                    store.record("T1:U1",enabled=True,**dict(event,**invalid))
            self.assertEqual(store.inventory("T1:U1"),[])
            with self.assertRaises(ValueError):
                store.inventory("T1:U1",101)
