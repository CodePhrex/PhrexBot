import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from learning_leases import LearningLeases
from research_quarantine import ResearchQuarantine
from source_intake import intake, source_url

class ResearchQuarantineTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.memory=NeuralMemory(Path(tmp.name)/"test.db")
        self.scope="T1:U1"
        self.jobs=LearningObjectives(self.memory)
        self.ident,_=self.jobs.queue(self.scope,"DNS")
        self.leases=LearningLeases(self.memory)
        self.quarantine=ResearchQuarantine(self.memory)
        self.candidate=intake("nist-csf",source_url("nist-csf"),"Example","Public test text")

    @patch("time.time",return_value=1000)
    def test_atomic_stage_and_isolation(self,clock):
        lease=self.leases.claim(self.scope)
        token=lease["token"]
        self.assertIsNone(self.quarantine.stage("T1:U2",self.ident,token,self.candidate))
        cid=self.quarantine.stage(self.scope,self.ident,token,self.candidate)
        self.assertIsNotNone(cid)
        self.assertIsNone(self.quarantine.stage(self.scope,self.ident,token,self.candidate))
        self.assertIsNone(self.leases.claim(self.scope))
        self.assertEqual(self.quarantine.inventory(self.scope)[0]["id"],cid)
        self.assertEqual(self.quarantine.inventory("T1:U2"),[])
        self.assertEqual(self.memory.count(self.scope),0)

    @patch("time.time",return_value=1000)
    def test_expired_and_cancelled(self,clock):
        first=self.leases.claim(self.scope,seconds=10)
        clock.return_value=1011
        self.assertIsNone(self.quarantine.stage(self.scope,self.ident,first["token"],self.candidate))
        second=self.leases.claim(self.scope)
        self.jobs.cancel(self.scope,self.ident)
        self.assertIsNone(self.quarantine.stage(self.scope,self.ident,second["token"],self.candidate))
        self.assertEqual(self.quarantine.inventory(self.scope),[])

    @patch("time.time",return_value=1000)
    def test_digest_rejection_does_not_consume_lease(self,clock):
        lease=self.leases.claim(self.scope)
        with self.assertRaises(ValueError):
            self.quarantine.stage(self.scope,self.ident,lease["token"],replace(self.candidate,digest="bad"))
        self.assertIsNotNone(self.quarantine.stage(self.scope,self.ident,lease["token"],self.candidate))
