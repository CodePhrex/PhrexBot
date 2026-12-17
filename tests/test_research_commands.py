import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from learning_leases import LearningLeases
from research_quarantine import ResearchQuarantine
from source_intake import intake,source_url
from memory_commands import memory_command

class ResearchCommandTests(unittest.TestCase):
    def test_review_pages_and_decision(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"memory.db"
            memory=NeuralMemory(path)
            scope="T1:U1"
            oid,_=LearningObjectives(memory).queue(scope,"DNS")
            lease=LearningLeases(memory).claim(scope)
            cid=ResearchQuarantine(memory).stage(scope,oid,lease["token"],intake("nist-csf",source_url("nist-csf"),"Test","a"*1800+"FINAL"))
            with patch.dict("os.environ",{"PHREX_MEMORY_DB":str(path),"PHREX_LEARNING_OBJECTIVES_ENABLED":"1","PHREX_RESEARCH_REVIEW_ENABLED":"0"}):
                def cmd(q,user="U1"):
                    return memory_command(q,{"user_id":user,"team_id":"T1"},"T1",{"U1","U2"})
                self.assertIn("disabled",cmd("learn candidates"))
                with patch.dict("os.environ",{"PHREX_RESEARCH_REVIEW_ENABLED":"1"}):
                    self.assertIn(cid,cmd("learn candidates"))
                    self.assertIn("No research",cmd("learn candidates","U2"))
                    self.assertIn("Page 1/2",cmd("learn review "+cid))
                    self.assertNotIn("FINAL",cmd("learn review "+cid))
                    self.assertIn("FINAL",cmd("learn review "+cid+" 2"))
                    self.assertIn("unavailable",cmd("learn review "+cid+" 3"))
                    self.assertIn("Usage",cmd("learn approve "+cid))
                    self.assertIn("unavailable",cmd("learn approve "+cid+" confirm","U2"))
                    self.assertIn("Knowledge ID",cmd("learn approve "+cid+" confirm"))
                    self.assertIn("already decided",cmd("learn approve "+cid+" confirm"))
                    self.assertIn("approved",cmd("learn candidates"))
                    self.assertEqual(memory.count(scope),1)
