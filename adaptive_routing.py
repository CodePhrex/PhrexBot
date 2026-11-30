"""Cloud-first for explicitly public input; operational evidence stays local."""
import os
import requests
from neural_engine import CloudIntelligence

def configured_cloud():
    if os.getenv("PHREX_CLOUD_ENABLED") != "true":
        return None
    model = os.getenv("PHREX_CLOUD_MODEL", "").strip()
    return CloudIntelligence(model, enabled=True) if model else None

def public_answer(cloud, local, question, **identity):
    if cloud is not None:
        try:
            return cloud.answer(question, public_approved=True, **identity)
        except (requests.RequestException, RuntimeError):
            pass
    return local.answer(question, {}, **identity)
