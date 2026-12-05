"""Local Ollama embedding adapter. No cloud models, proxies or redirects."""
import math
import re
import json
import requests

ENDPOINT = "http://127.0.0.1:11434/api/embed"
MAX_RESPONSE = 1024 * 1024


class EmbeddingUnavailable(RuntimeError):
    pass


class LocalEmbeddings:
    def __init__(self, model, timeout=30):
        # Explicitly allow only approved local embedding model names.
        if not isinstance(model, str) or not re.fullmatch(
            r"(?:nomic-embed-text|mxbai-embed-large|all-minilm)(?::[A-Za-z0-9_.-]{1,64})?", model
        ) or "cloud" in model.lower():
            raise ValueError("Unsupported local embedding model")
        if type(timeout) is not int or not 1 <= timeout <= 60:
            raise ValueError("Invalid embedding timeout")
        self.model = model
        self.timeout = timeout

    def embed(self, content):
        if not isinstance(content, str) or not content.strip() or len(content) > 16000:
            raise ValueError("Invalid embedding input")
        try:
            with requests.Session() as session:
                session.trust_env = False
                with session.post(ENDPOINT, json={"model": self.model, "input": content,
                    "truncate": False, "keep_alive": 0}, timeout=(3, self.timeout),
                    allow_redirects=False, stream=True) as response:
                    if response.status_code != 200:
                        raise EmbeddingUnavailable("Local embedding request failed")
                    raw = bytearray()
                    for chunk in response.iter_content(chunk_size=8192):
                        raw.extend(chunk)
                        if len(raw) > MAX_RESPONSE:
                            raise EmbeddingUnavailable("Embedding response too large")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise EmbeddingUnavailable("Invalid embedding response")
            vectors = payload.get("embeddings")
            if not isinstance(vectors, list) or len(vectors) != 1:
                raise EmbeddingUnavailable("Invalid embedding response")
            vector = vectors[0]
            if not isinstance(vector, list) or not 1 <= len(vector) <= 4096:
                raise EmbeddingUnavailable("Invalid embedding dimensions")
            if any(type(v) not in (int, float) or not math.isfinite(v) for v in vector):
                raise EmbeddingUnavailable("Invalid embedding values")
            norm = math.hypot(*vector)
            if not math.isfinite(norm) or norm == 0:
                raise EmbeddingUnavailable("Invalid embedding norm")
            return tuple(v / norm for v in vector)
        except (requests.RequestException, ValueError, OverflowError, OSError) as exc:
            raise EmbeddingUnavailable("Local embedding unavailable") from None
