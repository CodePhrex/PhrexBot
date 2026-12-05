"""Explicit private command worker; no ordinary provider routing or retry storage."""
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from knowledge_gateway import authorized_scope, KnowledgeDenied

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="phrex-private")
_slot = BoundedSemaphore(1)


def submit_explanation(question, body, team, administrators, respond):
    enabled = os.getenv("PHREX_PRIVATE_INFERENCE_ENABLED") == "1"
    verified = os.getenv("PHREX_PRIVATE_LOCAL_VERIFIED") == "1"
    try:
        authorized_scope(body, team, administrators, "local",
                         enabled=enabled, local_verified=verified)
    except KnowledgeDenied:
        respond(text="Private knowledge inference unavailable or unauthorized.", response_type="ephemeral", mrkdwn=False)
        return
    path = os.getenv("PHREX_MEMORY_DB", "")
    model = os.getenv("PHREX_PRIVATE_MODEL", "")
    if not path or not Path(path).is_absolute() or model != "llama3.2:latest":
        respond(text="Private knowledge configuration unavailable.", response_type="ephemeral", mrkdwn=False)
        return
    if not isinstance(question, str) or not question.strip() or len(question) > 512:
        respond(text="Usage: /phrex explain question (up to 512 characters)", response_type="ephemeral", mrkdwn=False)
        return
    if not _slot.acquire(blocking=False):
        respond(text="Private knowledge engine busy.", response_type="ephemeral", mrkdwn=False)
        return
    identity = {"user_id": body["user_id"], "team_id": body["team_id"]}
    def work():
        try:
            from neural_memory import NeuralMemory
            from hybrid_retrieval import HybridRetrieval
            from private_knowledge_inference import answer_private
            memory = NeuralMemory(path)
            answer = answer_private(memory, HybridRetrieval(memory), question, identity,
                                    team, administrators, model, enabled=enabled, local_verified=verified)
        except Exception:
            answer = "Private knowledge inference unavailable. No cloud fallback attempted."
        try:
            respond(text=answer[:3000], response_type="ephemeral", mrkdwn=False)
        finally:
            _slot.release()
    try:
        _pool.submit(work)
    except Exception:
        _slot.release()
        respond(text="Private knowledge execution unavailable.", response_type="ephemeral", mrkdwn=False)
