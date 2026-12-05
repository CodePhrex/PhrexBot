"""Local knowledge storage. Retrieved content is data, never executable policy."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class NeuralMemory:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS knowledge (
                id TEXT PRIMARY KEY, scope TEXT NOT NULL, actor TEXT NOT NULL,
                subject TEXT NOT NULL, content TEXT NOT NULL, source TEXT NOT NULL,
                created_at TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS knowledge_scope ON knowledge(scope, created_at)")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _validate(value, limit):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError("Invalid knowledge field")
        return value.strip()

    def teach(self, scope, actor, subject, content, source="manual"):
        scope = self._validate(scope, 256)
        actor = self._validate(actor, 256)
        subject = self._validate(subject, 256)
        content = self._validate(content, 16000)
        source = self._validate(source, 2048)
        ident = uuid4().hex
        with self._db() as db:
            db.execute("INSERT INTO knowledge VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (ident, scope, actor, subject, content, source,
                        datetime.now(timezone.utc).isoformat()))
        return ident

    def recall(self, scope, query, limit=10):
        scope = self._validate(scope, 256)
        query = self._validate(query, 256)
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("Invalid recall limit")
        pattern = "%" + query.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        with self._db() as db:
            return [dict(row) for row in db.execute(
                """SELECT * FROM knowledge WHERE scope = ? AND
                (subject LIKE ? ESCAPE '!' OR content LIKE ? ESCAPE '!')
                ORDER BY created_at DESC, id LIMIT ?""",
                (scope, pattern, pattern, limit))]

    def count(self, scope):
        scope = self._validate(scope, 256)
        with self._db() as db:
            return db.execute("SELECT COUNT(*) FROM knowledge WHERE scope = ?", (scope,)).fetchone()[0]

    def correct(self, scope, actor, ident, content):
        scope = self._validate(scope, 256)
        actor = self._validate(actor, 256)
        ident = self._validate(ident, 32)
        content = self._validate(content, 16000)
        with self._db() as db:
            return db.execute(
                "UPDATE knowledge SET content=?, actor=?, source=CASE WHEN source LIKE 'document:%' THEN source ELSE ? END, created_at=? WHERE scope=? AND id=?",
                (content, actor, "manual correction", datetime.now(timezone.utc).isoformat(), scope, ident)
            ).rowcount == 1

    def forget(self, scope, ident):
        scope = self._validate(scope, 256)
        ident = self._validate(ident, 32)
        with self._db() as db:
            db.execute("PRAGMA secure_delete=ON")
            return db.execute("DELETE FROM knowledge WHERE scope=? AND id=?", (scope, ident)).rowcount == 1
