"""Trusted routing metadata, separate from generated text."""
TIERS = frozenset(("Neural Cloud","Neural Lite","Neural Core","Operational Intelligence"))

class AttributedAnswer(str):
    def __new__(cls, answer, tier):
        if not isinstance(answer,str) or not answer.strip() or tier not in TIERS:
            raise ValueError("Invalid attributed answer")
        obj = super().__new__(cls,answer)
        obj.tier = tier
        return obj
