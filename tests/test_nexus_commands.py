import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from memory_commands import memory_command
from neural_memory import NeuralMemory
from command_audit import classify

class NexusCommandTests(unittest.TestCase):
    def test_authorization_and_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            path=str(Path(folder)/"test.db")
            m=NeuralMemory(path)
            a,b,c=[m.teach("T1:U1","U1",s,"Fixture") for s in ("A","B","C")]
            other=m.teach("T1:U2","U2","Other","Fixture")
            with patch.dict(os.environ,{"PHREX_MEMORY_DB":path,"PHREX_NEXUS_ENABLED":"1"}):
                def cmd(q,user="U1",team="T1"):
                    return memory_command(q,{"team_id":team,"user_id":user},"T1",{"U1","U2"})
                self.assertIn("Administrator access required",cmd("nexus",team="T2"))
                self.assertIn("Usage",cmd(f"nexus link {a} supports {b}"))
                self.assertIn("0 stored",cmd("nexus"))
                self.assertIn("invalid",cmd(f"nexus link {a} supports {other} confirm"))
                edge=cmd(f"nexus link {a} supports {b} confirm").split()[-1]
                self.assertIn("already exists",cmd(f"nexus link {a} supports {b} confirm"))
                self.assertIn(edge,cmd(f"nexus neighbors {a}"))
                self.assertIn("unavailable",cmd(f"nexus inspect {edge}","U2"))
                self.assertIn("Evidence attached",cmd(f"nexus evidence {edge} {c} confirm"))
                self.assertIn("asserted_with_attached_evidence",cmd(f"nexus inspect {edge}"))
                self.assertIn("Evidence detached",cmd(f"nexus detach {edge} {c} confirm"))
                self.assertIn("Relationship removed",cmd(f"nexus unlink {edge} confirm"))
                self.assertIn("0 stored",cmd("nexus"))
                self.assertEqual(classify(f"nexus inspect {edge}",{}),("nexus",{}))
                with patch.dict(os.environ,{"PHREX_NEXUS_ENABLED":"0"}):
                    self.assertIn("disabled",cmd("nexus"))
