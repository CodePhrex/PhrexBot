"""Local screening boundary; never sends private content to a screening service."""
from groq_registry import require_model

def screen_public(question, *, approved=False, screener=None,
                  model="meta-llama/llama-prompt-guard-2-22m"):
    from adaptive_routing import classify
    if approved is not True or not isinstance(question, str) or len(question)>4000:
        return False
    canonical = question.strip().lower().rstrip(".!? ")
    if not canonical or classify(canonical) != (canonical, True):
        return False
    if screener is None:
        return True
    require_model(model, "screening")
    try:
        return screener(model, canonical) is True
    except Exception:
        return False
