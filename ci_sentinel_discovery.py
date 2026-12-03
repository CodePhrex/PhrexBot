"""Bounded, read-only discovery; candidates require independent verification."""
from datetime import datetime
from ci_sentinel import REPOSITORIES, FAILURES
from ci_sentinel_diagnostics import SHA

def discover(item, api):
    try:
        repo,rid,attempt,sha=(item[k] for k in ("repository","run_id","attempt","head_sha"))
        if repo not in REPOSITORIES or any(type(v) is not int or v<=0 for v in (rid,attempt)) or not isinstance(sha,str) or not SHA.fullmatch(sha):
            return []
        old=api.run(repo,rid)
        if (old["id"]!=rid or old["run_attempt"]!=attempt or old["head_sha"]!=sha or
            old["repository"]["full_name"]!=repo or old["head_repository"]["full_name"]!=repo or
            old["status"]!="completed" or old["conclusion"] not in FAILURES):
            return []
        event,branch,wid=old["event"],old["head_branch"],old["workflow_id"]
        if event not in ("push","pull_request") or not isinstance(branch,str) or not branch or type(wid) is not int or wid<=0:
            return []
        if event=="push" and branch=="main":
            target=api.main_sha(repo)
            number=0
        else:
            prs=old["pull_requests"]
            if len(prs)!=1:
                return []
            number=prs[0]["number"]
            if type(number) is not int or number<=0:
                return []
            pr=api.pr(repo,number)
            if (pr["number"]!=number or pr["head"]["repo"]["full_name"]!=repo or
                pr["base"]["repo"]["full_name"]!=repo or pr["base"]["ref"]!="main" or
                pr["head"]["ref"]!=branch or pr["draft"] is not False or
                not (pr["state"]=="open" or (pr["state"]=="closed" and pr.get("merged") is True))):
                return []
            target=pr["head"]["sha"]
        if not isinstance(target,str) or not SHA.fullmatch(target) or target==sha:
            return []
        if api.is_ancestor(repo,sha,target) is not True:
            return []
        rows=api.successful_runs(repo,wid,branch,event,target)
        if not isinstance(rows,list) or len(rows)>20:
            return []
        cutoff=datetime.fromisoformat(old["updated_at"].replace("Z","+00:00"))
        found=set()
        for r in rows:
            if (type(r["id"]) is int and r["id"]>0 and r["id"]!=rid and
                r["workflow_id"]==wid and r["event"]==event and r["head_branch"]==branch and
                r["head_sha"]==target and r["repository"]["full_name"]==repo and
                r["head_repository"]["full_name"]==repo and r["status"]=="completed" and
                r["conclusion"]=="success" and
                datetime.fromisoformat(r["created_at"].replace("Z","+00:00"))>cutoff and
                (number==0 or [p["number"] for p in r["pull_requests"]]==[number])):
                found.add(r["id"])
        return [{"run_id":v,"expected_sha":target} for v in sorted(found)]
    except Exception:
        return []
