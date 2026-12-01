"""Read-only exact-head CI verification and bounded, non-executable diagnostics."""
import re
from ci_sentinel import REPOSITORIES, FAILURES

MAX_LOG_BYTES=256*1024
MAX_JOBS=50
SHA=re.compile(r"^[a-f0-9]{40}$")
RULES=(
    ("test_failure",re.compile(r"assertionerror|test result: failed|failed tests|tests? failed|\bpytest.*failed",re.I)),
    ("compile_failure",re.compile(r"error\[E\d+\]|error CS\d+|compilation failed|syntaxerror",re.I)),
    ("dependency_failure",re.compile(r"could not resolve|no matching distribution|dependency resolution|npm ERR!.*ERESOLVE",re.I)),
    ("infrastructure",re.compile(r"runner lost|connection timed out|no space left on device|service unavailable",re.I)),
)
def classify(log):
    if not isinstance(log,str):
        return "unknown"
    found=[label for label,pattern in RULES if pattern.search(log)]
    return found[0] if len(found)==1 else ("mixed" if found else "unknown")

def diagnose(incident, api, allowed=REPOSITORIES):
    """api is an injected read-only transport. Results omit raw logs and secrets.
    PR association is authoritative from GitHub; ambiguous or incomplete evidence blocks.
    """
    try:
        repo,run_id,attempt,sha=(incident[k] for k in ("repository","run_id","attempt","head_sha"))
        if repo not in allowed or type(run_id) is not int or run_id<=0 or type(attempt) is not int or attempt<=0 or not isinstance(sha,str) or not SHA.fullmatch(sha):
            return {"state":"blocked","reason":"invalid_incident"}
        run=api.run(repo,run_id)
        if run["id"]!=run_id or run["repository"]["full_name"]!=repo or run["head_sha"]!=sha:
            return {"state":"blocked","reason":"run_identity_mismatch"}
        if run["run_attempt"]!=attempt:
            return {"state":"stale","reason":"attempt_changed"}
        if run["status"]!="completed" or run["conclusion"] not in FAILURES:
            return {"state":"stale","reason":"no_current_failure"}
        if run.get("head_repository",{}).get("full_name")!=repo:
            return {"state":"blocked","reason":"foreign_head"}
        if run["event"]=="pull_request":
            prs=run["pull_requests"]
            if len(prs)!=1:
                return {"state":"blocked","reason":"ambiguous_pr"}
            number=prs[0]["number"]
            if type(number) is not int or number<=0:
                return {"state":"blocked","reason":"invalid_pr"}
            pr=api.pr(repo,number)
            if pr["number"]!=number or pr["base"]["repo"]["full_name"]!=repo or pr["base"]["ref"]!="main" or pr["head"]["repo"]["full_name"]!=repo:
                return {"state":"blocked","reason":"pr_scope_mismatch"}
            if pr["state"]!="open" or pr.get("draft") is not False or pr["head"]["sha"]!=sha:
                return {"state":"stale","reason":"pr_head_changed"}
        elif run["event"]=="push" and run["head_branch"]=="main":
            if api.main_sha(repo)!=sha:
                return {"state":"stale","reason":"main_head_changed"}
        else:
            return {"state":"blocked","reason":"unsupported_event"}
        jobs=api.jobs(repo,run_id,attempt)
        if not jobs or len(jobs)>MAX_JOBS:
            return {"state":"blocked","reason":"incomplete_jobs"}
        failed=[]
        for job in jobs:
            if job["run_id"]!=run_id or job.get("run_attempt")!=attempt or job["status"]!="completed":
                return {"state":"blocked","reason":"job_identity_mismatch"}
            if job["conclusion"] in FAILURES:
                job_id=job["id"]
                if type(job_id) is not int or job_id<=0:
                    return {"state":"blocked","reason":"invalid_job"}
                log=api.log(repo,job_id,MAX_LOG_BYTES)
                failed.append({"job_id":job_id,"classification":classify(log)})
        if not failed:
            return {"state":"blocked","reason":"no_failed_job_evidence"}
        return {"state":"diagnosed","repository":repo,"run_id":run_id,"attempt":attempt,"head_sha":sha,"failed_jobs":failed}
    except Exception:
        return {"state":"blocked","reason":"evidence_unavailable"}
