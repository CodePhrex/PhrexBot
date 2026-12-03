"""Read-only verification of explicitly identified replacement CI runs."""
from datetime import datetime
from ci_sentinel import REPOSITORIES, FAILURES
from ci_sentinel_diagnostics import SHA, MAX_JOBS

def verify_replacement(item, api, run_id, expected_sha, required_jobs):
    """Return evidence, not authorization or proof of Sentinel causation.
    Support same-PR evidence or successive main-branch pushes.
    Caller supplies trusted required job names and expected current head.
    """
    try:
        repo, original_id, attempt, sha=(item[k] for k in ("repository","run_id","attempt","head_sha"))
        if repo not in REPOSITORIES or any(type(x) is not int or x<=0 for x in (original_id,attempt,run_id)) or original_id==run_id:
            return None
        if not all(isinstance(x,str) and SHA.fullmatch(x) for x in (sha,expected_sha)):
            return None
        if not isinstance(required_jobs,(tuple,list,set,frozenset)) or not required_jobs or len(required_jobs)>MAX_JOBS or not all(isinstance(x,str) and x for x in required_jobs):
            return None
        old=api.run(repo,original_id)
        new=api.run(repo,run_id)
        for run,rid,head in ((old,original_id,sha),(new,run_id,expected_sha)):
            if (run["id"]!=rid or run["repository"]["full_name"]!=repo or
                run["head_repository"]["full_name"]!=repo or run["head_sha"]!=head or
                run["event"] not in ("pull_request","push") or run["status"]!="completed"):
                return None
        if old["run_attempt"]!=attempt or old["conclusion"] not in FAILURES or new["conclusion"]!="success":
            return None
        if type(old["workflow_id"]) is not int or old["workflow_id"]<=0 or old["workflow_id"]!=new["workflow_id"]:
            return None
        if datetime.fromisoformat(new["created_at"].replace("Z","+00:00"))<=datetime.fromisoformat(old["updated_at"].replace("Z","+00:00")):
            return None
        if old["event"]!=new["event"]:
            return None
        main_push=old["event"]=="push" and old.get("head_branch")=="main"
        if main_push:
            # Zero is the explicit non-PR sentinel in the existing ledger schema.
            if old["head_branch"]!="main" or new["head_branch"]!="main" or sha==expected_sha:
                return None
            if api.main_sha(repo)!=expected_sha:
                return None
            number=0
        else:
            prs=old["pull_requests"]
            if len(prs)!=1:
                return None
            number=prs[0]["number"]
            if type(number) is not int or number<=0 or [p["number"] for p in new["pull_requests"]]!=[number]:
                return None
            pr=api.pr(repo,number)
            if (pr["number"]!=number or not (pr["state"]=="open" or
                (pr["state"]=="closed" and pr.get("merged") is True)) or pr["draft"] is not False or
                pr["head"]["sha"]!=expected_sha or pr["head"]["repo"]["full_name"]!=repo or
                pr["base"]["repo"]["full_name"]!=repo or pr["base"]["ref"]!="main"):
                return None
            if pr["state"]=="closed":
                merge_sha=pr.get("merge_commit_sha")
                if not isinstance(merge_sha,str) or not SHA.fullmatch(merge_sha) or not pr.get("merged_at"):
                    return None
                if api.is_ancestor(repo,merge_sha,api.main_sha(repo)) is not True:
                    return None
            if old["event"]=="push":
                branch=old["head_branch"]
                if not isinstance(branch,str) or not branch or branch=="main" or new["head_branch"]!=branch or pr["head"]["ref"]!=branch or sha==expected_sha:
                    return None
                if api.is_ancestor(repo,sha,expected_sha) is not True:
                    return None
        newer_attempt=new["run_attempt"]
        if type(newer_attempt) is not int or newer_attempt<=0:
            return None
        jobs=api.jobs(repo,run_id,newer_attempt)
        if not jobs or len(jobs)>MAX_JOBS:
            return None
        ids=set()
        for job in jobs:
            if (type(job["id"]) is not int or job["id"]<=0 or job["id"] in ids or
                job["run_id"]!=run_id or job["run_attempt"]!=newer_attempt or
                job["status"]!="completed" or job["conclusion"]!="success"):
                return None
            ids.add(job["id"])
        if not set(required_jobs).issubset({job["name"] for job in jobs}):
            return None
        if main_push and api.main_sha(repo)!=expected_sha:
            return None
        if not main_push:
            current=api.pr(repo,number)
            if current!=pr:
                return None
        return {"observation":"replacement_run_succeeded","repository":repo,
                "original_run_id":original_id,"original_attempt":attempt,"original_head_sha":sha,
                "replacement_run_id":run_id,"replacement_attempt":newer_attempt,
                "replacement_head_sha":expected_sha,"workflow_id":new["workflow_id"],"pr_number":number}
    except Exception:
        return None
