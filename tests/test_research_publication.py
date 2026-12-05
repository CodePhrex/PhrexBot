import tempfile
import unittest
from pathlib import Path
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from learning_leases import LearningLeases
from research_quarantine import ResearchQuarantine
from research_publication import ResearchPublication
from source_intake import intake,source_url

class PublicationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.memory=NeuralMemory(Path(tmp.name)/"memory.db")
        self.jobs=LearningObjectives(self.memory)
        self.scope="T1:U1"
        self.objective,_=self.jobs.queue(self.scope,"DNS")
        lease=LearningLeases(self.memory).claim(self.scope)
        self.cid=ResearchQuarantine(self.memory).stage(self.scope,self.objective,lease["token"],
            intake("nist-csf",source_url("nist-csf"),"Example","DNS test evidence"))
        self.gate=ResearchPublication(self.memory)
        self.body={"team_id":"T1","user_id":"U1"}

    def decide(self,**kw):
        return self.gate.decide(self.body,"T1",{"U1"},self.cid,**kw)

    def test_review_and_explicit_approval(self):
        self.assertEqual(self.gate.review(self.body,"T1",{"U1"},self.cid,enabled=True)["decision"],"pending")
        with self.assertRaises(ValueError):
            self.decide(approve=True,enabled=True)
        self.assertEqual(self.memory.count(self.scope),0)
        result=self.decide(approve=True,confirm=True,enabled=True)
        self.assertEqual(result["decision"],"approved")
        self.assertEqual(self.memory.recall(self.scope,"DNS")[0]["id"],result["knowledge_id"])
        self.assertIsNone(self.decide(approve=True,confirm=True,enabled=True))
        self.assertEqual(self.memory.count(self.scope),1)

    def test_denial_and_scope(self):
        with self.assertRaises(PermissionError):
            self.decide(approve=True,confirm=True)
        other={"team_id":"T1","user_id":"U2"}
        self.assertIsNone(self.gate.review(other,"T1",{"U2"},self.cid,enabled=True))
        self.assertIsNone(self.gate.decide(other,"T1",{"U2"},self.cid,approve=True,confirm=True,enabled=True))
        self.assertEqual(self.memory.count(self.scope),0)

    def test_cancel_and_reject(self):
        self.jobs.cancel(self.scope,self.objective)
        self.assertIsNone(self.decide(approve=True,confirm=True,enabled=True))
        self.assertEqual(self.decide(approve=False,confirm=True,enabled=True)["decision"],"rejected")
        self.assertEqual(self.memory.count(self.scope),0)

    def test_tamper_rollback(self):
        with self.memory._db() as db:
            db.execute("UPDATE research_candidates SET content='changed' WHERE id=?",(self.cid,))
        with self.assertRaises(ValueError):
            self.decide(approve=True,confirm=True,enabled=True)
        self.assertEqual(self.memory.count(self.scope),0)
        self.assertEqual(self.gate.review(self.body,"T1",{"U1"},self.cid,enabled=True)["decision"],"pending")
