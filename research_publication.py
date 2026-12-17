"""Explicit administrator review of quarantined research; no automatic approval."""
import re
from uuid import uuid4
from datetime import datetime, timezone
from research_quarantine import ResearchQuarantine
from source_intake import intake

class ResearchPublication:
    def __init__(self,memory):
        self.memory=memory
        ResearchQuarantine(memory)
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS research_reviews (
                candidate_id TEXT PRIMARY KEY, scope TEXT NOT NULL,
                actor TEXT NOT NULL, decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')),
                knowledge_id TEXT, reviewed_at TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS research_review_scope ON research_reviews(scope)")

    @staticmethod
    def _identity(body,team,administrators,enabled):
        user=body.get("user_id") if isinstance(body,dict) else None
        if (enabled is not True or not isinstance(team,str) or not re.fullmatch(r"[A-Z0-9]{1,64}",team)
            or not isinstance(user,str) or not re.fullmatch(r"[A-Z0-9]{1,64}",user)
            or body.get("team_id")!=team or user not in administrators):
            raise PermissionError("Research review unavailable")
        return team+":"+user,user

    def review(self,body,team,administrators,ident,*,enabled=False):
        scope,_=self._identity(body,team,administrators,enabled)
        if not isinstance(ident,str) or not re.fullmatch(r"[a-f0-9]{32}",ident):
            raise ValueError("Invalid candidate ID")
        with self.memory._db() as db:
            row=db.execute("""SELECT c.*,o.subject,COALESCE(r.decision,'pending') AS decision
                FROM research_candidates c JOIN learning_objectives o ON o.id=c.objective_id AND o.scope=c.scope
                LEFT JOIN research_reviews r ON r.candidate_id=c.id AND r.scope=c.scope
                WHERE c.scope=? AND c.id=?""",(scope,ident)).fetchone()
            return dict(row) if row else None

    def decide(self,body,team,administrators,ident,*,approve,confirm=False,enabled=False):
        scope,user=self._identity(body,team,administrators,enabled)
        if not isinstance(ident,str) or not re.fullmatch(r"[a-f0-9]{32}",ident) or type(approve) is not bool or confirm is not True:
            raise ValueError("Explicit research decision required")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("""SELECT c.*,o.subject,o.state,l.outcome FROM research_candidates c
                JOIN learning_objectives o ON o.id=c.objective_id AND o.scope=c.scope
                JOIN learning_leases l ON l.objective_id=o.id AND l.scope=o.scope
                WHERE c.scope=? AND c.id=? AND NOT EXISTS
                (SELECT 1 FROM research_reviews r WHERE r.candidate_id=c.id)""",(scope,ident)).fetchone()
            if row is None:
                return None
            knowledge_id=None
            now=datetime.now(timezone.utc).isoformat()
            if approve:
                if row["state"]!="queued" or row["outcome"]!="completed":
                    return None
                candidate=intake(row["source_id"],row["url"],row["title"],row["content"])
                if candidate.digest!=row["digest"]:
                    raise ValueError("Candidate integrity failure")
                source="research:"+ident+":"+candidate.url
                knowledge_id=uuid4().hex
                db.execute("INSERT INTO knowledge VALUES (?,?,?,?,?,?,?)",
                    (knowledge_id,scope,user,row["subject"],candidate.content,source,now))
            db.execute("INSERT INTO research_reviews VALUES (?,?,?,?,?,?)",
                (ident,scope,user,"approved" if approve else "rejected",knowledge_id,now))
            return {"decision":"approved" if approve else "rejected","knowledge_id":knowledge_id}
