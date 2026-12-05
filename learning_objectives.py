"""Persistent, scoped learning objectives; no acquisition or execution side effects."""
import re
from uuid import uuid4
from datetime import datetime, timezone

class LearningObjectives:
    def __init__(self, memory):
        self.memory = memory
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS learning_objectives (
                id TEXT PRIMARY KEY, scope TEXT NOT NULL, subject TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('queued','cancelled')),
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS learning_scope ON learning_objectives(scope, created_at)")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS learning_active_subject ON learning_objectives(scope, subject COLLATE NOCASE) WHERE state='queued'")

    @staticmethod
    def _scope(scope):
        if not isinstance(scope, str) or not re.fullmatch(r"[A-Z0-9]{1,64}:[A-Z0-9]{1,64}", scope):
            raise ValueError("Invalid learning scope")
        return scope

    def queue(self, scope, subject):
        scope = self._scope(scope)
        if not isinstance(subject, str) or not subject.strip() or len(subject) > 256 or any(ord(c)<32 for c in subject):
            raise ValueError("Invalid subject")
        from access_policy import require_screened_text
        subject = require_screened_text(subject.strip())
        now = datetime.now(timezone.utc).isoformat()
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT id FROM learning_objectives WHERE scope=? AND subject=? COLLATE NOCASE AND state='queued'", (scope, subject)).fetchone()
            if existing:
                return existing["id"], False
            count = db.execute("SELECT COUNT(*) FROM learning_objectives WHERE scope=?", (scope,)).fetchone()[0]
            if count >= 100:
                raise ValueError("Learning objective capacity reached")
            ident = uuid4().hex
            db.execute("INSERT INTO learning_objectives VALUES (?,?,?,?,?,?)", (ident,scope,subject,"queued",now,now))
            return ident, True

    def inventory(self, scope, limit=20):
        scope = self._scope(scope)
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Invalid inventory limit")
        with self.memory._db() as db:
            return [dict(r) for r in db.execute("SELECT id,subject,state,created_at,updated_at FROM learning_objectives WHERE scope=? ORDER BY created_at DESC,id LIMIT ?",(scope,limit))]

    def cancel(self, scope, ident):
        scope = self._scope(scope)
        if not isinstance(ident,str) or not re.fullmatch(r"[a-f0-9]{32}", ident):
            raise ValueError("Invalid objective ID")
        with self.memory._db() as db:
            return db.execute("UPDATE learning_objectives SET state='cancelled',updated_at=? WHERE scope=? AND id=? AND state='queued'",(datetime.now(timezone.utc).isoformat(),scope,ident)).rowcount == 1
