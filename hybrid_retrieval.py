"""Local hybrid retrieval; retrieved content is untrusted evidence, not policy."""
from local_embeddings import EmbeddingUnavailable
from neural_memory import NeuralMemory
from knowledge_retrieval import KnowledgeRetrieval
from knowledge_vectors import KnowledgeVectors
from hybrid_ranking import fuse


class HybridRetrieval:
    def __init__(self, memory, embedder=None):
        self.memory = memory
        self.embedder = embedder
        self.lexical = KnowledgeRetrieval(memory)
        self.vectors = KnowledgeVectors(memory) if embedder is not None else None

    def search(self, scope, query, limit=5, budget=4000):
        scope = NeuralMemory._validate(scope, 256)
        query = NeuralMemory._validate(query, 512)
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("Invalid result limit")
        if type(budget) is not int or not 1 <= budget <= 16000:
            raise ValueError("Invalid content budget")
        lexical = self.lexical.search(scope, query, limit=20, budget=16000)
        semantic = []
        mode = "lexical"
        if self.embedder is not None:
            try:
                vector = self.embedder.embed(query)
                semantic = self.vectors.search(scope, self.embedder.model, vector, limit=20)
                mode = "hybrid" if semantic else "lexical_no_vectors"
            except EmbeddingUnavailable:
                mode = "lexical_embedding_unavailable"
        ranked = fuse(lexical, semantic, limit=20)
        results = []
        with self.memory._db() as db:
            db.execute("BEGIN")
            for hit in ranked:
                row = db.execute("SELECT id,subject,content,source,created_at FROM knowledge WHERE scope=? AND id=?",
                                 (scope, hit["id"])).fetchone()
                if row is None:
                    continue
                # Exclude changed lexical rows rather than reusing obsolete matches.
                previous = next((item for item in lexical if item["id"] == hit["id"]), None)
                if previous is not None and previous["created_at"] != row["created_at"]:
                    continue
                if "semantic" in hit["channels"]:
                    prior = next((item for item in semantic if item["id"] == hit["id"]), None)
                    if prior is None or prior["created_at"] != row["created_at"]:
                        continue
                    exists = db.execute("SELECT 1 FROM knowledge_vectors WHERE entry_id=? AND model=?",
                                        (hit["id"], self.embedder.model)).fetchone()
                    if not exists:
                        continue
                item = dict(row)
                item["content"] = item["content"][:budget]
                budget -= len(item["content"])
                item["channels"] = hit["channels"]
                item["rank_score"] = hit["score"]
                results.append(item)
                if budget == 0 or len(results) == limit:
                    break
        return {"mode": mode, "results": results}
