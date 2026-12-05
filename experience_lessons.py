"""Deterministic experiential lesson candidates; no knowledge publication or execution."""
import hashlib
import json
import re
from datetime import datetime,timezone
from uuid import uuid4
from learning_objectives import LearningObjectives
from experience_store import ExperienceStore

# Bounded, fixed observations; no causal claims or remediation recommendations.
TEMPLATES={
    ("ci_incident","failure"):"A CI failure was recorded. Establish the exact failing revision and diagnostic evidence before proposing a repair.",
    ("ci_incident","blocked"):"A CI incident required action. Establish authorization and available evidence before proceeding.",
    ("ci_repair","success"):"A successful recovery was recorded by Sentinel. Review its replacement CI evidence before relying on the recovery.",
    ("ci_repair","blocked"):"A repair was recorded as blocked. Resolve the applicable policy or evidence deficiency before retrying.",
    ("ci_repair","failure"):"A repair lifecycle failure was recorded. Review the failed dispatch or repair evidence before another attempt.",
    ("diagnostic","success"):"A diagnostic operation was recorded as successful. Its outcome alone does not establish the cause of an incident.",
    ("diagnostic","failure"):"A diagnostic failure was recorded. Inspect the diagnostic prerequisites before repeating the operation.",
    ("deployment","success"):"A deployment was recorded as successful. Confirm installed runtime health and rollback readiness.",
    ("deployment","failure"):"A deployment failure was recorded. Assess runtime health and rollback status before proceeding.",
    ("service_health","success"):"A passing service health observation was recorded. This does not establish sustained availability.",
    ("service_health","failure"):"A failing service health observation was recorded. Establish current runtime state before intervention.",
}

def _id(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{32}",value):
        raise ValueError("Invalid record identity")
    return value

def _revision(row):
    return hashlib.sha256(json.dumps([row[k] for k in ("id","scope","source","event_ref","kind","outcome","duration_ms","recorded_at")],separators=(",",":")).encode()).hexdigest()

class ExperienceLessons:
    def __init__(self,memory):
        self.memory=memory
        ExperienceStore(memory)
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS experience_lessons(
                id TEXT PRIMARY KEY,scope TEXT NOT NULL,experience_id TEXT NOT NULL,
                revision TEXT NOT NULL,template_version INTEGER NOT NULL,
                lesson TEXT NOT NULL,state TEXT NOT NULL CHECK(state IN ('quarantined','approved','rejected')),
                created_at TEXT NOT NULL,reviewed_at TEXT,reviewer TEXT,
                UNIQUE(scope,experience_id,revision,template_version))""")
            db.execute("CREATE INDEX IF NOT EXISTS experience_lessons_scope ON experience_lessons(scope,created_at)")
            db.execute("""CREATE TRIGGER IF NOT EXISTS experience_lessons_delete
                AFTER DELETE ON operational_experiences BEGIN
                DELETE FROM experience_lessons WHERE scope=OLD.scope AND experience_id=OLD.id;
                END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS experience_lessons_update
                AFTER UPDATE ON operational_experiences BEGIN
                DELETE FROM experience_lessons WHERE scope=OLD.scope AND experience_id=OLD.id;
                END""")

    def propose(self,scope,experience_id,*,enabled=False):
        scope=LearningObjectives._scope(scope)
        experience_id=_id(experience_id)
        if enabled is not True:
            raise ValueError("Lesson generation disabled")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM operational_experiences WHERE scope=? AND id=?",(scope,experience_id)).fetchone()
            if not row:
                raise ValueError("Experience unavailable")
            template=TEMPLATES.get((row["kind"],row["outcome"]))
            if template is None:
                raise ValueError("No eligible lesson template")
            rev=_revision(row)
            existing=db.execute("SELECT id FROM experience_lessons WHERE scope=? AND experience_id=? AND revision=? AND template_version=1",(scope,experience_id,rev)).fetchone()
            if existing:
                return existing["id"],False
            if db.execute("SELECT COUNT(*) FROM experience_lessons WHERE scope=?",(scope,)).fetchone()[0]>=1000:
                raise ValueError("Lesson capacity reached")
            ident=uuid4().hex
            db.execute("INSERT INTO experience_lessons VALUES (?,?,?,?,?,?,?,?,?,?)",(ident,scope,experience_id,rev,1,template,"quarantined",datetime.now(timezone.utc).isoformat(),None,None))
            return ident,True

    def review(self,scope,ident,actor,decision,*,confirm=False):
        scope=LearningObjectives._scope(scope)
        ident=_id(ident)
        if confirm is not True or actor!=scope.split(":")[1] or decision not in ("approved","rejected"):
            raise ValueError("Invalid or unconfirmed review")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            lesson=db.execute("SELECT * FROM experience_lessons WHERE scope=? AND id=? AND state='quarantined'",(scope,ident)).fetchone()
            if lesson is None:
                return False
            row=db.execute("SELECT * FROM operational_experiences WHERE scope=? AND id=?",(scope,lesson["experience_id"])).fetchone()
            if row is None or _revision(row)!=lesson["revision"] or lesson["template_version"]!=1 or TEMPLATES.get((row["kind"],row["outcome"]))!=lesson["lesson"]:
                raise ValueError("Lesson evidence invalidated")
            return db.execute("UPDATE experience_lessons SET state=?,reviewed_at=?,reviewer=? WHERE scope=? AND id=? AND state='quarantined'",(decision,datetime.now(timezone.utc).isoformat(),actor,scope,ident)).rowcount==1

    def inventory(self,scope,limit=20):
        scope=LearningObjectives._scope(scope)
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError("Invalid inventory limit")
        with self.memory._db() as db:
            rows=db.execute("""SELECT l.* FROM experience_lessons l JOIN operational_experiences e
                ON e.scope=l.scope AND e.id=l.experience_id WHERE l.scope=?
                ORDER BY l.created_at DESC,l.id LIMIT ?""",(scope,limit)).fetchall()
            result=[]
            for lesson in rows:
                evidence=db.execute("SELECT * FROM operational_experiences WHERE scope=? AND id=?",(scope,lesson["experience_id"])).fetchone()
                if evidence and _revision(evidence)==lesson["revision"] and lesson["template_version"]==1 and TEMPLATES.get((evidence["kind"],evidence["outcome"]))==lesson["lesson"]:
                    result.append({k:lesson[k] for k in ("id","experience_id","revision","lesson","state","created_at","reviewed_at","reviewer")})
            return result
