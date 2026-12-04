"""Independent evidence reconciliation; no repair execution or scheduling."""
import sqlite3
from contextlib import closing
from ci_sentinel import REPOSITORIES
from ci_sentinel_diagnostics import MAX_JOBS
from ci_sentinel_discovery import discover
from ci_sentinel_replacement_ledger import ReplacementEvidence

def cycle(path, api, job_policy, after=0, limit=5):
    """Return counts and a rowid cursor. Policy is supplied by trusted local caller."""
    if type(after) is not int or after<0 or type(limit) is not int or not 1<=limit<=10:
        raise ValueError("invalid cycle bounds")
    if not isinstance(job_policy,dict):
        raise ValueError("explicit job policy required")
    ledger=ReplacementEvidence(path)
    with closing(sqlite3.connect(str(path))) as db:
        db.row_factory=sqlite3.Row
        rows=db.execute("""SELECT i.rowid AS cursor,i.repository,i.run_id,i.attempt,i.head_sha
            FROM ci_incidents i WHERE i.rowid>? AND NOT EXISTS
            (SELECT 1 FROM ci_replacement_evidence e WHERE e.repository=i.repository
             AND e.run_id=i.run_id AND e.attempt=i.attempt AND e.head_sha=i.head_sha)
            ORDER BY i.rowid LIMIT ?""",(after,limit)).fetchall()
    result=dict(scanned=0,recorded=0,unverified=0,skipped=0,errors=0,next_cursor=after,budget_exhausted=False)
    for row in rows:
        if callable(getattr(api,"exhausted",None)) and api.exhausted() is True:
            result["budget_exhausted"]=True
            break
        item=dict(row)
        cursor=item.pop("cursor")
        previous_cursor=result["next_cursor"]
        result["next_cursor"]=cursor
        result["scanned"]+=1
        try:
            repo=item["repository"]
            if repo not in REPOSITORIES:
                result["skipped"]+=1
                continue
            old=api.run(repo,item["run_id"])
            wid=old["workflow_id"]
            jobs=job_policy.get((repo,wid)) if type(wid) is int and wid>0 else None
            if not isinstance(jobs,(tuple,list)) or not jobs or len(jobs)>MAX_JOBS or not all(isinstance(j,str) and j.strip() for j in jobs):
                result["skipped"]+=1
                continue
            candidates=discover(item,api)
            for candidate in candidates[:2]:
                state=ledger.reconcile(item,api,candidate["run_id"],candidate["expected_sha"],jobs)
                if state=="recorded":
                    result["recorded"]+=1
                    break
                if state=="duplicate":
                    break
            else:
                result["unverified"]+=1
        except Exception:
            result["errors"]+=1
        finally:
            if callable(getattr(api,"exhausted",None)) and api.exhausted() is True:
                result["budget_exhausted"]=True
                result["next_cursor"]=previous_cursor
    if callable(getattr(api,"exhausted",None)) and api.exhausted() is True:
        result["budget_exhausted"]=True
    if not result["budget_exhausted"] and len(rows)<limit:
        result["next_cursor"]=0
    return result
