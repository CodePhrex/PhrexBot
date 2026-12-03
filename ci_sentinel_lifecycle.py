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
    "replacement_observed":"Independent successful replacement CI evidence recorded.",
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


# Fixed presentation labels only; never interpolate diagnostic logs or arbitrary reason text.
REASON_LABELS={
    "invalid_incident":"Incident identity invalid",
    "run_identity_mismatch":"GitHub run identity mismatch",
    "attempt_changed":"A different run attempt is current",
    "no_current_failure":"Run no longer reports a current failure",
    "foreign_head":"Head belongs to another repository",
    "ambiguous_pr":"Pull request association is ambiguous",
    "invalid_pr":"Pull request identity invalid",
    "pr_scope_mismatch":"Pull request outside approved scope",
    "pr_head_changed":"Pull request changed or is no longer eligible",
    "main_head_changed":"Main branch head changed",
    "unsupported_event":"Workflow trigger outside approved repair scope",
    "incomplete_jobs":"Job evidence incomplete",
    "job_identity_mismatch":"Job identity mismatch",
    "invalid_job":"Job identity invalid",
    "no_failed_job_evidence":"No failed job evidence",
    "evidence_unavailable":"Required diagnostic evidence unavailable",
    "authorization_denied":"Repair authorization denied",
    "authorization_error":"Authorization check failed",
    "diagnostic_unverified":"Diagnostic reason unverified",
}
CLASSIFICATION_LABELS={
    "test_failure":"Test failure", "compile_failure":"Compilation failure",
    "dependency_failure":"Dependency failure", "infrastructure":"Infrastructure failure",
    "mixed":"Mixed failure evidence", "unknown":"Unknown",
}

def detailed_message(repository,run_id,attempt,head_sha,state,reason=None,classification=None):
    body=message(repository,run_id,attempt,head_sha,state)
    if body is None or state!="blocked":
        return body
    why=REASON_LABELS.get(reason,"Not recorded / unverified") if isinstance(reason,str) else "Not recorded / unverified"
    kind=CLASSIFICATION_LABELS.get(classification,"Not recorded / unverified") if isinstance(classification,str) else "Not recorded / unverified"
    return (body+"\n"
            +f"*Failure classification:* {kind}\n"
            +f"*Policy decision:* {why}\n"
            +"*Recovery:* Not verified by this notification.\n"
            +"*Next action:* Inspect the failed run and verify a replacement build before closing the incident.")
