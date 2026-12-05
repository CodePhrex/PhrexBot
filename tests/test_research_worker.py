import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from research_quarantine import ResearchQuarantine
from research_worker import run_once,select_source
from source_intake import intake,source_url

class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.memory=NeuralMemory(Path(tmp.name)/"test.db")
        self.scope="T1:U1"
        self.jobs=LearningObjectives(self.memory)

    @patch("research_worker.acquire_bounded")
    def test_disabled_and_unsupported(self,acquire):
        self.jobs.queue(self.scope,"Unknown topic")
        self.assertEqual(run_once(self.memory,self.scope)["status"],"disabled")
        self.assertEqual(run_once(self.memory,self.scope,enabled=True)["status"],"unsupported_subject")
        acquire.assert_not_called()

    @patch("research_worker.acquire_bounded")
    def test_quarantine_only(self,acquire):
        oid,_=self.jobs.queue(self.scope,"Python functions")
        acquire.return_value=intake("python-docs",source_url("python-docs"),"Example","Python functions are callable.")
        result=run_once(self.memory,self.scope,enabled=True)
        self.assertEqual(result["status"],"quarantined")
        self.assertEqual(result["objective_id"],oid)
        acquire.assert_called_once_with("python-docs",timeout=30)
        self.assertEqual(self.memory.count(self.scope),0)
        self.assertEqual(ResearchQuarantine(self.memory).inventory(self.scope)[0]["id"],result["candidate_id"])
        self.assertEqual(run_once(self.memory,self.scope,enabled=True)["status"],"idle")

    @patch("research_worker.acquire_bounded")
    def test_irrelevant_and_cancelled(self,acquire):
        oid,_=self.jobs.queue(self.scope,"Python functions")
        acquire.return_value=intake("python-docs",source_url("python-docs"),"Example","Python reference")
        self.assertEqual(run_once(self.memory,self.scope,enabled=True)["status"],"insufficient_relevance")
        self.assertEqual(ResearchQuarantine(self.memory).inventory(self.scope),[])
        other="T1:U2"
        oid,_=self.jobs.queue(other,"Python")
        def cancel(*a,**kw):
            self.jobs.cancel(other,oid)
            return intake("python-docs",source_url("python-docs"),"Example","Python")
        acquire.side_effect=cancel
        self.assertEqual(run_once(self.memory,other,enabled=True)["status"],"lease_lost")
        self.assertEqual(ResearchQuarantine(self.memory).inventory(other),[])

    def test_ambiguous_source(self):
        self.assertIsNone(select_source("Python SQLite"))
