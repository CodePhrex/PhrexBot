"""Persistent scoped operational observations. No raw logs or automatic lessons."""
from datetime import datetime,timezone
from uuid import uuid4
import re
from learning_objectives import LearningObjectives

KINDS={"ci_incident","ci_repair","diagnostic","deployment","service_health"}
OUTCOMES={"success","failure","blocked","unknown"}
SOURCES={"sentinel","phrex","administrator"}

class ExperienceStore:
    def __init__(self,memory):
        self.memory=memory
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS operational_experiences(
                id TEXT PRIMARY KEY, scope TEXT NOT NULL, source TEXT NOT NULL,
                event_ref TEXT NOT NULL, kind TEXT NOT NULL, outcome TEXT NOT NULL,
                duration_ms INTEGER, recorded_at TEXT NOT NULL,
                UNIQUE(scope,source,event_ref))""")
            db.execute("CREATE INDEX IF NOT EXISTS experience_scope ON operational_experiences(scope,recorded_at)")

    def record(self,scope,*,source,event_ref,kind,outcome,duration_ms=None,enabled=False):
        scope=LearningObjectives._scope(scope)
        if enabled is not True:
            raise ValueError("Experience intake disabled")
        if not isinstance(source,str) or source not in SOURCES or not isinstance(kind,str) or kind not in KINDS or not isinstance(outcome,str) or outcome not in OUTCOMES:
            raise ValueError("Invalid observation classification")
        # Opaque UUID/digest only; never accept raw logs, URLs, commands or identifiers.
        if not isinstance(event_ref,str) or not re.fullmatch(r"[a-f0-9]{32}|[a-f0-9]{64}",event_ref):
            raise ValueError("Invalid observation reference")
        if duration_ms is not None and (type(duration_ms) is not int or not 0<=duration_ms<=86400000):
            raise ValueError("Invalid duration")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            old=db.execute("SELECT * FROM operational_experiences WHERE scope=? AND source=? AND event_ref=?",(scope,source,event_ref)).fetchone()
            if old:
                if (old["kind"],old["outcome"],old["duration_ms"])!=(kind,outcome,duration_ms):
                    raise ValueError("Conflicting observation replay")
                return old["id"],False
            if db.execute("SELECT COUNT(*) FROM operational_experiences WHERE scope=?",(scope,)).fetchone()[0]>=1000:
                raise ValueError("Experience capacity reached")
            ident=uuid4().hex
            db.execute("INSERT INTO operational_experiences VALUES (?,?,?,?,?,?,?,?)",(ident,scope,source,event_ref,kind,outcome,duration_ms,datetime.now(timezone.utc).isoformat()))
            return ident,True

    def inventory(self,scope,limit=20):
        scope=LearningObjectives._scope(scope)
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError("Invalid inventory limit")
        with self.memory._db() as db:
            return [dict(r) for r in db.execute("SELECT id,source,event_ref,kind,outcome,duration_ms,recorded_at FROM operational_experiences WHERE scope=? ORDER BY recorded_at DESC,id LIMIT ?",(scope,limit))]

    def remove(self,scope,ident,*,confirm=False):
        scope=LearningObjectives._scope(scope)
        if confirm is not True or not isinstance(ident,str) or not re.fullmatch(r"[a-f0-9]{32}",ident):
            raise ValueError("Invalid or unconfirmed removal")
        with self.memory._db() as db:
            return db.execute("DELETE FROM operational_experiences WHERE scope=? AND id=?",(scope,ident)).rowcount==1
