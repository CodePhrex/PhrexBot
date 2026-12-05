import tempfile
import unittest
from pathlib import Path
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives

class LearningObjectivesTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"memory.db"
        self.jobs=LearningObjectives(NeuralMemory(self.path))

    def test_persistence_dedup_and_cancel(self):
        ident,created=self.jobs.queue("T1:U1","DNS")
        self.assertTrue(created)
        self.assertEqual(self.jobs.queue("T1:U1","dns"),(ident,False))
        reopened=LearningObjectives(NeuralMemory(self.path))
        self.assertEqual(reopened.inventory("T1:U1")[0]["id"],ident)
        self.assertTrue(reopened.cancel("T1:U1",ident))
        self.assertFalse(reopened.cancel("T1:U1",ident))
        self.assertNotEqual(reopened.queue("T1:U1","DNS")[0],ident)

    def test_scope_isolation(self):
        ident,_=self.jobs.queue("T1:U1","DNS")
        self.assertEqual(self.jobs.inventory("T1:U2"),[])
        self.assertFalse(self.jobs.cancel("T1:U2",ident))
        self.assertNotEqual(self.jobs.queue("T1:U2","DNS")[0],ident)

    def test_validation(self):
        for scope,subject in [("*","DNS"),("T1:U1",""),("T1:U1","x"*257),("T1:U1","TOKEN=example"),("T1:U1","line\nbreak")]:
            with self.assertRaises(ValueError):
                self.jobs.queue(scope,subject)
        with self.assertRaises(ValueError):
            self.jobs.inventory("T1:U1",101)

    def test_bounded_capacity(self):
        for n in range(100):
            self.jobs.queue("T1:U1",f"Subject {n}")
        with self.assertRaises(ValueError):
            self.jobs.queue("T1:U1","Overflow")
        self.assertEqual(len(self.jobs.inventory("T1:U1",100)),100)
        self.assertTrue(self.jobs.queue("T1:U2","Independent")[1])
