import tempfile,unittest,sqlite3,json,hmac,hashlib
from pathlib import Path
from contextlib import closing
from neural_memory import NeuralMemory
from ci_sentinel import IncidentStore
from experience_store import ExperienceStore
from experience_ci import collect_incidents

class CIExperienceTests(unittest.TestCase):
    def test_authenticated_fixture_and_readonly_replay(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/"ci.db"
            incidents=IncidentStore(p)
            m=NeuralMemory(Path(d)/"memory.db")
            secret=b"x"*32
            def ingest(repo,run,conclusion):
                body=json.dumps({"action":"completed","repository":{"full_name":repo},"workflow_run":{"status":"completed","conclusion":conclusion,"id":run,"run_attempt":1,"head_sha":"a"*40}}).encode()
                return incidents.ingest(body,{"X-GitHub-Event":"workflow_run","X-Hub-Signature-256":"sha256="+hmac.new(secret,body,hashlib.sha256).hexdigest()},secret)
            self.assertEqual(ingest("CodePhrex/PhrexBot",1,"failure"),"accepted")
            self.assertEqual(ingest("CodePhrex/DroidLab",2,"failure"),"accepted")
            self.assertEqual(ingest("CodePhrex/PhrexBot",3,"action_required"),"accepted")
            before=p.read_bytes()
            s="T1:U1"; allowed={"CodePhrex/PhrexBot"}
            self.assertEqual(collect_incidents(m,s,p,repositories=allowed)["status"],"disabled")
            first=collect_incidents(m,s,p,repositories=allowed,enabled=True,limit=2)
            self.assertEqual(first["recorded"],1)
            self.assertEqual(first["skipped"],1)
            second=collect_incidents(m,s,p,repositories=allowed,enabled=True,after_rowid=first["next_rowid"])
            self.assertEqual(second["recorded"],1)
            self.assertEqual(collect_incidents(m,s,p,repositories=allowed,enabled=True)["duplicate"],2)
            rows=ExperienceStore(m).inventory(s)
            self.assertEqual({r["outcome"] for r in rows},{"failure","blocked"})
            self.assertTrue(all(r["kind"]=="ci_incident" and len(r["event_ref"])==64 for r in rows))
            self.assertEqual(ExperienceStore(m).inventory("T1:U2"),[])
            self.assertEqual(m.count(s),0)
            self.assertEqual(p.read_bytes(),before)

    def test_invalid_inputs_and_rows(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/"ci.db"; IncidentStore(p)
            m=NeuralMemory(Path(d)/"memory.db")
            with closing(sqlite3.connect(p)) as db, db:
                db.execute("INSERT INTO ci_incidents VALUES (?,?,?,?,?,?,?)",("CodePhrex/PhrexBot",1,1,"invalid","failure","fixture","pending"))
            result=collect_incidents(m,"T1:U1",p,repositories={"CodePhrex/PhrexBot"},enabled=True)
            self.assertEqual(result["rejected"],1)
            for allowed in [set(),{"Other/Repo"}]:
                with self.assertRaises(ValueError):
                    collect_incidents(m,"T1:U1",p,repositories=allowed,enabled=True)
            with self.assertRaises(ValueError):
                collect_incidents(m,"T1:U1","relative.db",repositories={"CodePhrex/PhrexBot"},enabled=True)
            self.assertEqual(ExperienceStore(m).inventory("T1:U1"),[])
