"""Read Sentinel's recorded repair outcomes; no repair execution or success inference.
A recovered receipt is a recorded verification claim, not fresh GitHub verification.
Caller authorizes scope, repositories and trusted local database.
"""
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from contextlib import closing
from ci_sentinel import REPOSITORIES
from experience_store import ExperienceStore
from learning_objectives import LearningObjectives

OUTCOMES={"recovered":"success","blocked":"blocked","dead":"failure"}
SHA=re.compile(r"[a-f0-9]{40}")

def valid_identity(run,attempt,sha):
    return type(run) is int and run>0 and type(attempt) is int and attempt>0 and isinstance(sha,str) and SHA.fullmatch(sha) is not None

def verified_receipt(row):
    receipt=row["receipt"]
    if not isinstance(receipt,str) or len(receipt)>512:
        return False
    try:
        value=json.loads(receipt)
    except (ValueError,RecursionError):
        return False
    if not isinstance(value,dict) or set(value)!={"run_id","head_sha","attempt"}:
        return False
    if not valid_identity(value["run_id"],value["attempt"],value["head_sha"]):
        return False
    return value["run_id"]!=row["run_id"] or value["attempt"]>row["attempt"]

def collect_repairs(memory,scope,path,*,repositories,enabled=False,limit=50,after_rowid=0):
    scope=LearningObjectives._scope(scope)
    if enabled is not True:
        return {"status":"disabled"}
    if not isinstance(repositories,(set,frozenset)) or not repositories or not repositories<=REPOSITORIES:
        raise ValueError("Explicit authorized repositories required")
    if type(limit) is not int or not 1<=limit<=100 or type(after_rowid) is not int or not 0<=after_rowid<2**63:
        raise ValueError("Invalid collection bounds")
    source=Path(path)
    if not source.is_absolute() or not source.is_file() or source.is_symlink() or source.resolve()!=source or source.resolve()==Path(memory.path).resolve():
        raise ValueError("Separate trusted local incident store required")
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        rows=db.execute("""SELECT r.rowid,r.repository,r.run_id,r.attempt,r.head_sha,r.state,
            CASE WHEN length(r.receipt)<=512 THEN r.receipt ELSE NULL END AS receipt,
            i.conclusion AS incident_conclusion
            FROM ci_repair r LEFT JOIN ci_incidents i ON i.repository=r.repository
            AND i.run_id=r.run_id AND i.attempt=r.attempt AND i.head_sha=r.head_sha
            WHERE r.rowid>? ORDER BY r.rowid LIMIT ?""",(after_rowid,limit)).fetchall()
    store=ExperienceStore(memory)
    counts={"recorded":0,"duplicate":0,"skipped":0,"rejected":0,"unverified":0}
    cursor=after_rowid
    for row in rows:
        cursor=row["rowid"]
        repo,state=row["repository"],row["state"]
        if repo not in repositories:
            counts["skipped"]+=1
            continue
        if not valid_identity(row["run_id"],row["attempt"],row["head_sha"]) or row["incident_conclusion"] not in ("failure","timed_out","startup_failure","action_required"):
            counts["rejected"]+=1
            continue
        if state not in OUTCOMES:
            counts["unverified"]+=1
            continue
        if state=="recovered" and not verified_receipt(row):
            counts["rejected"]+=1
            continue
        ref=hashlib.sha256(json.dumps(["sentinel-repair-v1",repo,row["run_id"],row["attempt"],row["head_sha"],state],separators=(",",":")).encode()).hexdigest()
        _,created=store.record(scope,source="sentinel",event_ref=ref,kind="ci_repair",outcome=OUTCOMES[state],enabled=True)
        counts["recorded" if created else "duplicate"]+=1
    # Mutable repair rows require rescanning from zero after each complete pass.
    # Cursor is a pagination aid, not a permanent high-water mark.
    return {"status":"ok","examined":len(rows),"next_rowid":cursor,"more_possible":len(rows)==limit,"rescan_required":True,**counts}
