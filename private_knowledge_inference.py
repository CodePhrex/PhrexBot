"""Explicit private inference; no standard router, retry cache, or cloud fallback."""
import re
import requests
from intelligence import LocalIntelligence
from knowledge_gateway import authorized_scope, build_context, EVIDENCE_POLICY, KnowledgeDenied


def answer_private(memory, retrieval, question, body, team, administrators, model, *,
                   enabled=False, local_verified=False):
    scope = authorized_scope(body, team, administrators, "local",
                             enabled=enabled, local_verified=local_verified)
    if not isinstance(question, str) or not question.strip() or len(question) > 512:
        raise ValueError("Invalid private question")
    # Restrict the initial deployment to the approved local lightweight model.
    # Actual model identity and local execution must be verified at deployment.
    if model != "llama3.2:latest":
        raise KnowledgeDenied("Private inference model not approved")
    if retrieval.embedder is not None:
        raise KnowledgeDenied("Private semantic provider not yet verified")
    hits = retrieval.search(scope, question, limit=5, budget=4000)["results"]
    context = build_context(memory, body, team, administrators, "local", hits,
                            enabled=enabled, local_verified=local_verified, budget=4000)
    if not context.source_ids:
        return "No relevant private knowledge found."
    with requests.Session() as session:
        session.trust_env = False
        ai = LocalIntelligence(model, session=session)
        answer = ai.answer(question, {"policy": EVIDENCE_POLICY, "private_evidence": context.evidence},
                           user_id=body["user_id"], team_id=body["team_id"],
                           expected_team=team, administrators=administrators)
    # Reserve delivery capacity for the authoritative retrieved IDs.
    suffix = "\n\nRetrieved source IDs: " + ", ".join(context.source_ids)
    budget = 3000 - len(suffix)
    if len(answer) > budget:
        marker = "\n[Answer truncated]"
        answer = answer[:budget - len(marker)] + marker
    return answer + suffix
