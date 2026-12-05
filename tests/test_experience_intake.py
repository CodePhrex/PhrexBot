import tempfile,unittest
from pathlib import Path
from neural_memory import NeuralMemory
from experience_store import ExperienceStore
from experience_intake import ingest_event

class IntakeTests(unittest.TestCase):
    def test_sanitized_idempotent_intake(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            event={"schema":1,"source":"phrex","event":"diagnostic_completed","operation_id":"a"*32,"duration_ms":123}
            self.assertEqual(ingest_event(m,s,event)["status"],"disabled")
            result=ingest_event(m,s,event,enabled=True)
            self.assertEqual(result["status"],"recorded")
            self.assertEqual(ingest_event(m,s,event,enabled=True)["status"],"duplicate")
            rows=ExperienceStore(m).inventory(s)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["kind"],"diagnostic")
            self.assertEqual(rows[0]["outcome"],"success")
            self.assertEqual(rows[0]["duration_ms"],123)
            self.assertNotEqual(rows[0]["event_ref"],event["operation_id"])
            self.assertEqual(len(rows[0]["event_ref"]),64)
            with self.assertRaises(ValueError):
                ingest_event(m,s,dict(event,event="diagnostic_failed"),enabled=True)
            self.assertEqual(ExperienceStore(m).inventory("T1:U2"),[])
            self.assertEqual(m.count(s),0)

    def test_reject_unapproved_fields_and_values(self):
        with tempfile.TemporaryDirectory() as d:
            m=NeuralMemory(Path(d)/"test.db")
            s="T1:U1"
            event={"schema":1,"source":"phrex","event":"deployment_completed","operation_id":"b"*32}
            for changes in [{"log":"private data"},{"token":"secret"},{"source":"sentinel"},{"event":"deployment_unknown"},{"event":[]},{"schema":True},{"operation_id":"raw command"},{"duration_ms":-1},{"duration_ms":True},{"scope":"T1:U2"}]:
                with self.assertRaises(ValueError):
                    ingest_event(m,s,dict(event,**changes),enabled=True)
            self.assertEqual(ExperienceStore(m).inventory(s),[])
