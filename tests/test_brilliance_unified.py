import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from memory_commands import memory_command
from neural_memory import NeuralMemory
from learning_objectives import LearningObjectives
from command_audit import classify

class UnifiedTests(unittest.TestCase):
    def test_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            path=str(Path(folder)/"test.db")
            with patch.dict(os.environ,{"PHREX_MEMORY_DB":path,"PHREX_LEARNING_OBJECTIVES_ENABLED":"1"}):
                def cmd(q,user="U1"):
                    return memory_command(q,{"team_id":"T1","user_id":user},"T1",{"U1"})
                self.assertIn("Administrator access required",cmd("master Linux","U2"))
                self.assertIn("1 routable; 23 blocked",cmd("master Linux"))
                self.assertEqual(LearningObjectives(NeuralMemory(path)).inventory("T1:U1"),[])
                self.assertIn("1 newly queued",cmd("master Linux confirm"))
                self.assertIn("0 newly queued; 1 existing",cmd("master Linux confirm"))
                self.assertIn("24 objectives; 1 routable",cmd("brilliance"))
                self.assertIn("No mastery",cmd("brilliance"))
                self.assertEqual(classify("master Linux confirm",{}),("master",{}))
                self.assertEqual(classify("brilliance",{}),("brilliance",{}))
                with patch.dict(os.environ,{"PHREX_LEARNING_OBJECTIVES_ENABLED":"0"}):
                    self.assertIn("disabled",cmd("master Linux confirm"))
