import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from research_worker import run_once
from research_publication import ResearchPublication
from source_intake import intake,source_url
from brilliance_assessment import assess,assessment_report

class AssessmentTests(unittest.TestCase):
    def test_retrieval_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            m=NeuralMemory(Path(folder)/"test.db")
            scope="T1:U1"
            self.assertIn("not assessed",assessment_report(m,scope,"assess Linux"))
            LearningObjectives(m).queue(scope,"Linux kernel")
            with patch("research_worker.acquire_bounded",return_value=intake("linux-kernel",source_url("linux-kernel"),"Fixture","Linux kernel reference")):
                result=run_once(m,scope,enabled=True)
            self.assertIn("0/24 objectives testable",assessment_report(m,scope,"assess Linux"))
            d=ResearchPublication(m).decide({"team_id":"T1","user_id":"U1"},"T1",{"U1"},result["candidate_id"],approve=True,confirm=True,enabled=True)
            self.assertEqual(assess(m,scope,"Linux")[0]["status"],"retrieved")
            self.assertIn("1/1 retrieved",assessment_report(m,scope,"assess Linux"))
            self.assertIn("0/24 objectives testable",assessment_report(m,"T1:U2","assess Linux"))
            with patch("brilliance_assessment.KnowledgeRetrieval.search",return_value=[]):
                self.assertEqual(assess(m,scope,"Linux")[0]["status"],"retrieval_miss")
            m.forget(scope,d["knowledge_id"])
            self.assertIn("0/24 objectives testable",assessment_report(m,scope,"assess Linux"))
