"""Local lexical retrieval. Results are untrusted data, not instructions."""
import re
from neural_memory import NeuralMemory


class KnowledgeRetrieval:
    def __init__(self, memory):
        self.memory = memory
        with memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS retrieval_schema (version INTEGER PRIMARY KEY)")
            if not db.execute("SELECT 1 FROM retrieval_schema WHERE version=1").fetchone():
                db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
                    subject, content, content='knowledge', content_rowid='rowid')""")
                db.execute("""CREATE TRIGGER IF NOT EXISTS knowledge_fts_insert AFTER INSERT ON knowledge BEGIN
                    INSERT INTO knowledge_fts(rowid,subject,content) VALUES(new.rowid,new.subject,new.content); END""")
                db.execute("""CREATE TRIGGER IF NOT EXISTS knowledge_fts_delete AFTER DELETE ON knowledge BEGIN
                    INSERT INTO knowledge_fts(knowledge_fts,rowid,subject,content) VALUES('delete',old.rowid,old.subject,old.content); END""")
                db.execute("""CREATE TRIGGER IF NOT EXISTS knowledge_fts_update AFTER UPDATE ON knowledge BEGIN
                    INSERT INTO knowledge_fts(knowledge_fts,rowid,subject,content) VALUES('delete',old.rowid,old.subject,old.content);
                    INSERT INTO knowledge_fts(rowid,subject,content) VALUES(new.rowid,new.subject,new.content); END""")
                db.execute("INSERT INTO knowledge_fts(knowledge_fts) VALUES('rebuild')")
                db.execute("INSERT INTO retrieval_schema VALUES(1)")

    def search(self, scope, query, limit=5, budget=4000):
        scope = NeuralMemory._validate(scope, 256)
        query = NeuralMemory._validate(query, 512)
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("Invalid result limit")
        if type(budget) is not int or not 1 <= budget <= 16000:
            raise ValueError("Invalid context budget")
        terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query.casefold())))[:16]
        if not terms:
            return []
        expression = " OR ".join('"' + term + '"' for term in terms)
        with self.memory._db() as db:
            rows = db.execute("""SELECT k.id,k.subject,k.content,k.source,k.created_at
                FROM knowledge_fts JOIN knowledge k ON k.rowid=knowledge_fts.rowid
                WHERE knowledge_fts MATCH ? AND k.scope=?
                ORDER BY bm25(knowledge_fts, 3.0, 1.0), k.id LIMIT ?""",
                (expression, scope, limit))
            results = []
            for row in rows:
                item = dict(row)
                item["content"] = item["content"][:budget]
                budget -= len(item["content"])
                results.append(item)
                if budget == 0:
                    break
            return results
