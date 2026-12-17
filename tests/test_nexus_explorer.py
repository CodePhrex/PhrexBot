import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from neural_nexus import NeuralNexus
from nexus_commands import nexus_command

class ExplorerTests(unittest.TestCase):
    def test_graph_discovery_retrieval(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            a=m.teach(s,"U1","Linux kernel","Linux kernel memory driver")
            b=m.teach(s,"U1","<@U999>\nDrivers","Hardware interface")
            c=m.teach(s,"U1","Linux memory","Linux kernel memory")
            NeuralNexus(m).link(s,a,b,"related_to",confirm=True)
            result=nexus_command(m,s,f"explore {a} 1")
            self.assertIn(b,result)
            self.assertIn("&lt;@U999&gt;",result)
            self.assertNotIn("<@U999>",result)
            self.assertIn(c,nexus_command(m,s,f"discover {a}"))
            self.assertIn(b,nexus_command(m,s,"retrieve kernel"))
            self.assertIn("unavailable",nexus_command(m,"T1:U2",f"explore {a}"))
            self.assertIn("Usage",nexus_command(m,s,f"explore {a} 4"))
            self.assertLess(len(result),3000)
