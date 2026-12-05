"""Local vector cache. Callers authorize scope; never export vectors or content."""
import math
import struct
from neural_memory import NeuralMemory


class KnowledgeVectors:
    def __init__(self, memory):
        self.memory = memory
        with memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS knowledge_vectors (
                entry_id TEXT NOT NULL, model TEXT NOT NULL, dimensions INTEGER NOT NULL,
                vector BLOB NOT NULL, PRIMARY KEY(entry_id, model))""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS vector_invalidate_update
                AFTER UPDATE ON knowledge BEGIN
                DELETE FROM knowledge_vectors WHERE entry_id=old.id; END""")
            db.execute("""CREATE TRIGGER IF NOT EXISTS vector_invalidate_delete
                AFTER DELETE ON knowledge BEGIN
                DELETE FROM knowledge_vectors WHERE entry_id=old.id; END""")

    @staticmethod
    def normalize(values):
        if not isinstance(values, (tuple, list)) or not 1 <= len(values) <= 4096:
            raise ValueError("Invalid vector dimensions")
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
            raise ValueError("Invalid vector values")
        norm = math.hypot(*values)
        if not math.isfinite(norm) or not norm:
            raise ValueError("Invalid vector norm")
        return tuple(v / norm for v in values)

    def index(self, scope, entry_id, embedder):
        scope = NeuralMemory._validate(scope, 256)
        entry_id = NeuralMemory._validate(entry_id, 32)
        model = NeuralMemory._validate(embedder.model, 128)
        with self.memory._db() as db:
            row = db.execute("SELECT subject,content,created_at FROM knowledge WHERE scope=? AND id=?",
                             (scope, entry_id)).fetchone()
        if row is None:
            return False
        snapshot = tuple(row)
        # Network work occurs outside the write transaction.
        vector = self.normalize(embedder.embed(snapshot[0] + "\n" + snapshot[1]))
        data = struct.pack("<" + "f" * len(vector), *vector)
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT subject,content,created_at FROM knowledge WHERE scope=? AND id=?",
                                 (scope, entry_id)).fetchone()
            if current is None or tuple(current) != snapshot:
                return False
            db.execute("INSERT OR REPLACE INTO knowledge_vectors VALUES (?,?,?,?)",
                       (entry_id, model, len(vector), data))
        return True

    def search(self, scope, model, query_vector, limit=5, max_candidates=1000):
        scope = NeuralMemory._validate(scope, 256)
        model = NeuralMemory._validate(model, 128)
        query = self.normalize(query_vector)
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("Invalid result limit")
        if type(max_candidates) is not int or not 1 <= max_candidates <= 5000:
            raise ValueError("Invalid candidate limit")
        with self.memory._db() as db:
            rows = db.execute("""SELECT k.id,k.subject,k.source,k.created_at,v.vector
                FROM knowledge_vectors v JOIN knowledge k ON k.id=v.entry_id
                WHERE k.scope=? AND v.model=? AND v.dimensions=?
                ORDER BY k.created_at DESC,k.id LIMIT ?""",
                (scope, model, len(query), max_candidates))
            ranked = []
            for row in rows:
                vector = struct.unpack("<" + "f" * len(query), row["vector"])
                score = max(-1.0, min(1.0, math.fsum(a*b for a,b in zip(query,vector))))
                ranked.append(dict(id=row["id"], subject=row["subject"], source=row["source"], created_at=row["created_at"], similarity=score))
            ranked.sort(key=lambda item: (-item["similarity"], item["id"]))
            return ranked[:limit]
