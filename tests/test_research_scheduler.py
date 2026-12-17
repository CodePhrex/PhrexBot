import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from learning_leases import LearningLeases
from research_quarantine import ResearchQuarantine
from research_publication import ResearchPublication
from source_intake import intake,source_url
from learning_status import inventory
from research_scheduler import tick

class SchedulerTests(unittest.TestCase):
    def test_config_gate(self):
        with patch("research_scheduler.run_once") as run:
            self.assertEqual(tick({})["status"],"disabled")
            config={k:"1" for k in ("PHREX_LEARNING_OBJECTIVES_ENABLED","PHREX_RESEARCH_REVIEW_ENABLED","PHREX_RESEARCH_EXECUTION_ENABLED")}
            config.update(SLACK_TEAM_ID="T1",PHREX_RESEARCH_USER="U1",PHREX_ADMIN_USERS="*")
            self.assertEqual(tick(config)["status"],"configuration_rejected")
            run.assert_not_called()
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"memory.db"
                NeuralMemory(path)
                config.update(PHREX_ADMIN_USERS="U1",PHREX_MEMORY_DB=str(path))
                run.return_value={"status":"idle","subject":"private"}
                self.assertEqual(tick(config),{"status":"idle"})
                self.assertEqual(run.call_args.args[1],"T1:U1")
                self.assertTrue(run.call_args.kwargs["enabled"])

    def test_effective_state(self):
        with tempfile.TemporaryDirectory() as folder:
            memory=NeuralMemory(Path(folder)/"memory.db")
            scope="T1:U1"
            oid,_=LearningObjectives(memory).queue(scope,"Python")
            self.assertEqual(inventory(memory,scope)[0]["state"],"queued")
            lease=LearningLeases(memory).claim(scope)
            self.assertEqual(inventory(memory,scope)[0]["state"],"running")
            cid=ResearchQuarantine(memory).stage(scope,oid,lease["token"],intake("python-docs",source_url("python-docs"),"Test","Python"))
            self.assertEqual(inventory(memory,scope)[0]["state"],"quarantined")
            ResearchPublication(memory).decide({"team_id":"T1","user_id":"U1"},"T1",{"U1"},cid,approve=True,confirm=True,enabled=True)
            self.assertEqual(inventory(memory,scope)[0]["state"],"published")
            self.assertEqual(inventory(memory,"T1:U2"),[])
