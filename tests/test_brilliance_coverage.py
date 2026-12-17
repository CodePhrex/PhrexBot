import unittest,tempfile
from pathlib import Path
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from brilliance_coverage import coverage,coverage_report
from research_worker import run_once
from research_publication import ResearchPublication
from source_intake import intake,source_url
from unittest.mock import patch

class CoverageTests(unittest.TestCase):
    def test_scope_and_retained_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            memory=NeuralMemory(Path(folder)/"test.db")
            scope="T1:U1"
            jobs=LearningObjectives(memory)
            jobs.queue(scope,"Linux kernel")
            self.assertEqual(coverage(memory,scope,"Linux")[0]["objectives"][0]["state"],"queued")
            self.assertEqual(coverage(memory,"T1:U2","Linux")[0]["objectives"][0]["state"],"not_enrolled")
            with patch("research_worker.acquire_bounded",return_value=intake("linux-kernel",source_url("linux-kernel"),"Example","Linux kernel")):
                result=run_once(memory,scope,enabled=True)
            self.assertEqual(coverage(memory,scope,"Linux")[0]["objectives"][0]["state"],"quarantined")
            decision=ResearchPublication(memory).decide({"team_id":"T1","user_id":"U1"},"T1",{"U1"},result["candidate_id"],approve=True,confirm=True,enabled=True)
            self.assertIn("1/24 retained published evidence",coverage_report(memory,scope,"coverage Linux"))
            memory.forget(scope,decision["knowledge_id"])
            self.assertIn("0/24 retained published evidence",coverage_report(memory,scope,"coverage Linux"))
            self.assertEqual(coverage(memory,scope,"Linux")[0]["objectives"][0]["state"],"published_evidence_changed_or_removed")
