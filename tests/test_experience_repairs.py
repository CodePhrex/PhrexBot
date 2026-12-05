import tempfile,unittest,sqlite3,json
from pathlib import Path
from contextlib import closing
from neural_memory import NeuralMemory
from ci_sentinel import IncidentStore
from ci_sentinel_repair import RepairQueue
from experience_store import ExperienceStore
from experience_repairs import collect_repairs

class RepairExperienceTests(unittest.TestCase):
    def test_recorded_outcomes_and_rescan(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/"ci.db"
            IncidentStore(p); RepairQueue(p)
            m=NeuralMemory(Path(d)/"memory.db")
            repo="CodePhrex/PhrexBot"; scope="T1:U1"
            with closing(sqlite3.connect(p)) as db, db:
                for run,state,receipt in [(1,"recovered",json.dumps({"run_id":10,"head_sha":"b"*40,"attempt":1})),(2,"blocked",None),(3,"dead",None),(4,"dispatched","candidate"),(5,"recovered","invalid"),(6,"recovered",json.dumps({"run_id":6,"head_sha":"a"*40,"attempt":1}))]:
                    db.execute("INSERT INTO ci_incidents(repository,run_id,attempt,head_sha,conclusion,received_at) VALUES(?,?,?,?,?,?)",(repo,run,1,"a"*40,"failure","fixture"))
                    db.execute("INSERT INTO ci_repair(repository,run_id,attempt,head_sha,state,receipt) VALUES(?,?,?,?,?,?)",(repo,run,1,"a"*40,state,receipt))
            before=p.read_bytes()
            self.assertEqual(collect_repairs(m,scope,p,repositories={repo})["status"],"disabled")
            result=collect_repairs(m,scope,p,repositories={repo},enabled=True)
            self.assertEqual((result["recorded"],result["unverified"],result["rejected"]),(3,1,2))
            self.assertTrue(result["rescan_required"])
            self.assertEqual({r["outcome"] for r in ExperienceStore(m).inventory(scope)},{"success","blocked","failure"})
            self.assertEqual(collect_repairs(m,scope,p,repositories={repo},enabled=True)["duplicate"],3)
            self.assertEqual(p.read_bytes(),before)
            self.assertEqual(ExperienceStore(m).inventory("T1:U2"),[])
            self.assertEqual(m.count(scope),0)
            with closing(sqlite3.connect(p)) as db, db:
                db.execute("UPDATE ci_repair SET state='recovered',receipt=? WHERE run_id=4",(json.dumps({"run_id":4,"head_sha":"a"*40,"attempt":2}),))
            self.assertEqual(collect_repairs(m,scope,p,repositories={repo},enabled=True)["recorded"],1)
            self.assertEqual(collect_repairs(m,scope,p,repositories={"CodePhrex/DroidLab"},enabled=True)["skipped"],6)
            with self.assertRaises(ValueError):
                collect_repairs(m,scope,p,repositories=set(),enabled=True)
