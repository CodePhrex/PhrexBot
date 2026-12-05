import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from learning_leases import LearningLeases

class LearningLeaseTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"memory.db"
        self.memory=NeuralMemory(self.path)
        self.jobs=LearningObjectives(self.memory)
        self.leases=LearningLeases(self.memory)
        self.scope="T1:U1"
        self.ident,_=self.jobs.queue(self.scope,"DNS")

    @patch("learning_leases.time.time",return_value=1000)
    def test_exclusive_persistent_claim_and_completion(self,clock):
        claim=self.leases.claim(self.scope)
        self.assertEqual(claim["id"],self.ident)
        self.jobs.queue(self.scope,"TLS")
        reopened=LearningLeases(NeuralMemory(self.path))
        self.assertIsNone(reopened.claim(self.scope))
        self.assertFalse(reopened.finish("T1:U2",self.ident,claim["token"],success=True))
        self.assertTrue(reopened.finish(self.scope,self.ident,claim["token"],success=True))
        self.assertFalse(reopened.finish(self.scope,self.ident,claim["token"],success=True))
        self.assertNotEqual(reopened.claim(self.scope)["id"],self.ident)

    @patch("learning_leases.time.time",return_value=1000)
    def test_expiration_fences_stale_worker_and_bounds_attempts(self,clock):
        first=self.leases.claim(self.scope,seconds=10)
        clock.return_value=1011
        second=self.leases.claim(self.scope,seconds=10)
        self.assertFalse(self.leases.finish(self.scope,self.ident,first["token"],success=True))
        self.assertEqual(second["attempt"],2)
        clock.return_value=1022
        third=self.leases.claim(self.scope,seconds=10)
        self.assertEqual(third["attempt"],3)
        clock.return_value=1033
        self.assertIsNone(self.leases.claim(self.scope))
        self.assertFalse(self.leases.finish(self.scope,self.ident,third["token"],success=True))

    @patch("learning_leases.time.time",return_value=1000)
    def test_cancel_and_retry_backoff(self,clock):
        claim=self.leases.claim(self.scope)
        self.assertTrue(self.leases.finish(self.scope,self.ident,claim["token"],success=False))
        self.assertIsNone(self.leases.claim(self.scope))
        clock.return_value=1061
        claim=self.leases.claim(self.scope)
        self.assertTrue(self.jobs.cancel(self.scope,self.ident))
        self.assertFalse(self.leases.finish(self.scope,self.ident,claim["token"],success=True))
        self.assertIsNone(self.leases.claim(self.scope))

    def test_invalid_duration(self):
        with self.assertRaises(ValueError):
            self.leases.claim(self.scope,seconds=0)
