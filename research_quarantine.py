"""Scoped research quarantine; atomically fence staging and lease completion."""
import re
import time
from uuid import uuid4
from datetime import datetime, timezone
from learning_leases import LearningLeases
from learning_objectives import LearningObjectives
from source_intake import SourceCandidate, intake

class ResearchQuarantine:
    def __init__(self,memory):
        self.memory=memory
        LearningLeases(memory)
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS research_candidates (
                id TEXT PRIMARY KEY, scope TEXT NOT NULL, objective_id TEXT NOT NULL,
                source_id TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL,
                content TEXT NOT NULL, digest TEXT NOT NULL, staged_at TEXT NOT NULL,
                UNIQUE(scope,objective_id,source_id,digest))""")

    def stage(self,scope,ident,token,candidate):
        scope=LearningObjectives._scope(scope)
        if any(not isinstance(v,str) or not re.fullmatch(r"[a-f0-9]{32}",v) for v in (ident,token)):
            raise ValueError("Invalid lease identity")
        if not isinstance(candidate,SourceCandidate):
            raise ValueError("Invalid source candidate")
        checked=intake(candidate.source_id,candidate.url,candidate.title,candidate.content)
        if checked.digest!=candidate.digest:
            raise ValueError("Candidate digest mismatch")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            now=time.time()
            updated=db.execute("""UPDATE learning_leases SET outcome='completed',expires_at=?
                WHERE scope=? AND objective_id=? AND token=? AND outcome='leased' AND expires_at>?
                AND EXISTS(SELECT 1 FROM learning_objectives o WHERE o.id=learning_leases.objective_id
                AND o.scope=learning_leases.scope AND o.state='queued')""",(now,scope,ident,token,now))
            if updated.rowcount!=1:
                return None
            candidate_id=uuid4().hex
            db.execute("INSERT INTO research_candidates VALUES (?,?,?,?,?,?,?,?,?)",
                       (candidate_id,scope,ident,checked.source_id,checked.url,checked.title,
                        checked.content,checked.digest,datetime.now(timezone.utc).isoformat()))
            return candidate_id

    def inventory(self,scope,limit=10):
        scope=LearningObjectives._scope(scope)
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError("Invalid candidate inventory limit")
        with self.memory._db() as db:
            return [dict(r) for r in db.execute("""SELECT id,objective_id,source_id,url,title,digest,staged_at
                FROM research_candidates WHERE scope=? ORDER BY staged_at DESC,id LIMIT ?""",(scope,limit))]
