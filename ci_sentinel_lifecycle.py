"""Lifecycle notification formatter; no authority to execute or integrate repairs."""
import re
from ci_sentinel import REPOSITORIES
from ci_sentinel_outbox import CHANNEL

LABELS={
    "dispatched":"Candidate prepared; independent review required.",
    "review_required":"Patch inspected; independent review required.",
    "quarantined":"Candidate quarantined; manual disposition required.",
    "regression_passed":"Recorded regression evidence passed; no integration authorized.",
    "unverified":"Regression evidence unavailable or unverified.",
    "recovered":"Replacement CI recovery verified.",
    "blocked":"Repair blocked by policy or diagnostic evidence.",
    "uncertain":"Repair outcome uncertain; manual reconciliation required.",
}

def message(repository,run_id,attempt,head_sha,state):
    if repository not in REPOSITORIES or state not in LABELS:
        return None
    if type(run_id) is not int or run_id<=0 or type(attempt) is not int or attempt<=0:
        return None
    if not isinstance(head_sha,str) or not re.fullmatch("[a-f0-9]{40}",head_sha):
        return None
    return (f"*CODEPHREX | CI Sentinel* — {LABELS[state]}\n"
            f"{repository} · run {run_id} · attempt {attempt} · {head_sha[:12]}\n"
            f"https://github.com/{repository}/actions/runs/{run_id}")

def notify(send,repository,run_id,attempt,head_sha,state):
    """Single explicit send; caller must persist intent before invoking in production."""
    body=message(repository,run_id,attempt,head_sha,state)
    if body is None:
        return "rejected"
    try:
        result=send(CHANNEL,body)
        if (isinstance(result,dict) and result.get("ok") is True
            and result.get("channel")==CHANNEL
            and isinstance(result.get("ts"),str) and result["ts"]):
            return "sent"
        if isinstance(result,dict) and result.get("ok") is False and result.get("error")=="ratelimited":
            return "rate_limited"
    except Exception:
        pass
    return "uncertain"
