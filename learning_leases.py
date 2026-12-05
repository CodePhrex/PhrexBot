"""Durable scoped research leases. No network calls or knowledge writes."""
import re
import time
from uuid import uuid4
from learning_objectives import LearningObjectives

class LearningLeases:
    def __init__(self, memory):
        self.memory = memory
        LearningObjectives(memory)
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS learning_leases (
                objective_id TEXT PRIMARY KEY, scope TEXT NOT NULL,
                token TEXT NOT NULL, expires_at REAL NOT NULL,
                attempts INTEGER NOT NULL CHECK(attempts BETWEEN 1 AND 3),
                outcome TEXT NOT NULL CHECK(outcome IN ('leased','retry','exhausted','completed'))
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS learning_lease_scope ON learning_leases(scope, outcome)")

    def claim(self, scope, *, seconds=120):
        scope = LearningObjectives._scope(scope)
        if type(seconds) is not int or not 10 <= seconds <= 300:
            raise ValueError("Invalid lease duration")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            now = time.time()
            db.execute("UPDATE learning_leases SET outcome='exhausted' WHERE scope=? AND outcome='leased' AND expires_at<=? AND attempts>=3", (scope,now))
            if db.execute("""SELECT 1 FROM learning_leases l JOIN learning_objectives o
                ON o.id=l.objective_id AND o.scope=l.scope
                WHERE l.scope=? AND l.outcome='leased' AND l.expires_at>? AND o.state='queued'""", (scope,now)).fetchone():
                return None
            row = db.execute("""SELECT o.id,o.subject,COALESCE(l.attempts,0) AS attempts
                FROM learning_objectives o LEFT JOIN learning_leases l ON l.objective_id=o.id AND l.scope=o.scope
                WHERE o.scope=? AND o.state='queued' AND
                (l.objective_id IS NULL OR (l.attempts<3 AND l.expires_at<=? AND l.outcome IN ('leased','retry')))
                ORDER BY o.created_at,o.id LIMIT 1""",(scope,now)).fetchone()
            if row is None:
                return None
            token = uuid4().hex
            db.execute("""INSERT INTO learning_leases VALUES (?,?,?,?,?,'leased')
                ON CONFLICT(objective_id) DO UPDATE SET token=excluded.token,
                expires_at=excluded.expires_at, attempts=excluded.attempts, outcome='leased'""",
                (row["id"],scope,token,now+seconds,row["attempts"]+1))
            return {"id":row["id"],"subject":row["subject"],"token":token,"attempt":row["attempts"]+1,"expires_at":now+seconds}

    def finish(self, scope, ident, token, *, success):
        scope = LearningObjectives._scope(scope)
        if any(not isinstance(v,str) or not re.fullmatch(r"[a-f0-9]{32}",v) for v in (ident,token)) or type(success) is not bool:
            raise ValueError("Invalid lease completion")
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            now=time.time()
            return db.execute("""UPDATE learning_leases
                SET outcome=CASE WHEN ? THEN 'completed' WHEN attempts>=3 THEN 'exhausted' ELSE 'retry' END,
                    expires_at=?
                WHERE scope=? AND objective_id=? AND token=? AND outcome='leased' AND expires_at>?
                AND EXISTS(SELECT 1 FROM learning_objectives o WHERE o.id=learning_leases.objective_id
                    AND o.scope=learning_leases.scope AND o.state='queued')""",
                (success,now+60,scope,ident,token,now)).rowcount==1
