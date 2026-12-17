import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from research_worker import run_once
from research_publication import ResearchPublication
from source_intake import intake,source_url
from brilliance_evidence import compare,comparison_report

class EvidenceTests(unittest.TestCase):
    def test_comparison_scope_and_integrity(self):
        with tempfile.TemporaryDirectory() as folder:
            memory=NeuralMemory(Path(folder)/"test.db")
            jobs=LearningObjectives(memory)
            scope="T1:U1"
            phrase="public technical reference"
            ids=[]
            for subject,source in (("Python","python-docs"),("Linux kernel","linux-kernel")):
                jobs.queue(scope,subject)
                candidate=intake(source,source_url(source),"Fixture",subject+" "+phrase)
                with patch("research_worker.acquire_bounded",return_value=candidate):
                    result=run_once(memory,scope,enabled=True)
                decision=ResearchPublication(memory).decide({"team_id":"T1","user_id":"U1"},"T1",{"U1"},result["candidate_id"],approve=True,confirm=True,enabled=True)
                ids.append(decision["knowledge_id"])
            self.assertEqual(compare(memory,scope,phrase)["status"],"multiple_publisher_text_match")
            self.assertEqual(compare(memory,"T1:U2",phrase)["status"],"no_exact_match")
            self.assertEqual(compare(memory,scope,"public technical references")["status"],"no_exact_match")
            memory.forget(scope,ids[0])
            self.assertEqual(compare(memory,scope,phrase)["status"],"single_publisher_text_match")
            memory.correct(scope,"U1",ids[1],phrase)
            self.assertEqual(compare(memory,scope,phrase)["status"],"no_exact_match")
            self.assertIn("not disproof",comparison_report(memory,scope,"verify "+phrase))
            with self.assertRaises(ValueError):
                compare(memory,scope,"short")
