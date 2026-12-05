"""Fuse ranked identifiers without exposing raw knowledge or model prompts."""
import math


def fuse(lexical, semantic, limit=5, rank_constant=60, min_similarity=0.25):
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Invalid result limit")
    if type(rank_constant) is not int or not 1 <= rank_constant <= 1000:
        raise ValueError("Invalid rank constant")
    if type(min_similarity) not in (float, int) or not math.isfinite(min_similarity) or not -1 <= min_similarity <= 1:
        raise ValueError("Invalid similarity threshold")
    scores = {}
    for kind, rows in (("lexical", lexical), ("semantic", semantic)):
        seen = set()
        rank = 0
        for row in rows[:20]:
            ident = row["id"]
            if not isinstance(ident, str) or not ident:
                raise ValueError("Invalid entry identifier")
            if ident in seen:
                continue
            if kind == "semantic":
                similarity = row["similarity"]
                if type(similarity) not in (int, float) or not math.isfinite(similarity) or not -1 <= similarity <= 1:
                    raise ValueError("Invalid similarity")
                if similarity < min_similarity:
                    continue
            seen.add(ident)
            rank += 1
            item = scores.setdefault(ident, {"id": ident, "score": 0.0, "channels": []})
            item["score"] += 1 / (rank_constant + rank)
            item["channels"].append(kind)
    return sorted(scores.values(), key=lambda item: (-item["score"], item["id"]))[:limit]
