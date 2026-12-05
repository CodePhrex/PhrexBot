import tempfile,os,unittest
from pathlib import Path
from unittest.mock import patch
from neural_memory import NeuralMemory
from experience_store import ExperienceStore
from memory_commands import memory_command
from command_audit import classify

class ExperienceCommandTests(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            p=str(Path(d)/"memory.db")
            m=NeuralMemory(p)
            e,_=ExperienceStore(m).record("T1:U1",source="sentinel",event_ref="a"*64,kind="ci_repair",outcome="success",enabled=True)
            def cmd(q,user="U1",team="T1"):
                return memory_command(q,{"team_id":team,"user_id":user},"T1",{"U1","U2"})
            with patch.dict(os.environ,{"PHREX_MEMORY_DB":p,"PHREX_EXPERIENCE_ENABLED":"0"}):
                self.assertIn("disabled",cmd("experience"))
            with patch.dict(os.environ,{"PHREX_MEMORY_DB":p,"PHREX_EXPERIENCE_ENABLED":"1"}):
                self.assertIn("Administrator access required",cmd("experience",team="T2"))
                self.assertIn("Administrator access required",cmd("experience",user="U3"))
                self.assertIn(e,cmd("experience history"))
                self.assertNotIn(e,cmd("experience history",user="U2"))
                ident=cmd("experience propose "+e).split()[-1]
                self.assertIn("quarantined",cmd("experience lessons"))
                self.assertIn("No matching",cmd("experience retrieve recovery"))
                self.assertIn("Usage",cmd("experience approve "+ident))
                self.assertIn("unavailable",cmd("experience approve "+ident+" confirm",user="U2"))
                self.assertIn("approved",cmd("experience approve "+ident+" confirm"))
                self.assertIn(ident,cmd("experience retrieve recovery"))
                self.assertIn("100.0%",cmd("experience evaluate"))
                self.assertEqual(m.count("T1:U1"),0)
                self.assertEqual(classify("experience retrieve private words",{}),("experience",{}))
