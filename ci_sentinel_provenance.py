"""Read-only provenance resolution, never repair authorization."""
from ci_sentinel import REPOSITORIES
from ci_sentinel_diagnostics import SHA

def resolve_pr(repo, run, api):
    try:
        sha,branch=run["head_sha"],run["head_branch"]
        if (repo not in REPOSITORIES or run["repository"]["full_name"]!=repo or
            run["head_repository"]["full_name"]!=repo or
            run["event"] not in ("push","pull_request") or
            not isinstance(sha,str) or not SHA.fullmatch(sha) or
            not isinstance(branch,str) or not branch or branch=="main"):
            return None
        direct=run["pull_requests"]
        if not isinstance(direct,list) or len(direct)>1:
            return None
        associations=direct if direct else api.commit_prs(repo,sha)
        if not isinstance(associations,list) or len(associations)!=1:
            return None
        number=associations[0]["number"]
        if type(number) is not int or number<=0:
            return None
        pr=api.pr(repo,number)
        if (pr["number"]!=number or pr["head"]["repo"]["full_name"]!=repo or
            pr["base"]["repo"]["full_name"]!=repo or pr["base"]["ref"]!="main" or
            pr["head"]["ref"]!=branch or pr["draft"] is not False or
            not (pr["state"]=="open" or (pr["state"]=="closed" and pr.get("merged") is True))):
            return None
        target=pr["head"]["sha"]
        if not isinstance(target,str) or not SHA.fullmatch(target):
            return None
        if api.is_ancestor(repo,sha,target) is not True:
            return None
        if pr["state"]=="closed":
            merge=pr.get("merge_commit_sha")
            if not isinstance(merge,str) or not SHA.fullmatch(merge) or not pr.get("merged_at"):
                return None
            if api.is_ancestor(repo,merge,api.main_sha(repo)) is not True:
                return None
        return number
    except Exception:
        return None
