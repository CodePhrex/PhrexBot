"""Read bounded Sentinel incident snapshots into scoped, metadata-only experience.
Caller must authorize the scope and repository mapping and supply a trusted local store.
A stored incident is an observation, not independent proof of webhook authentication.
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

OUTCOME={"failure":"failure","timed_out":"failure","startup_failure":"failure","action_required":"blocked"}

def collect_incidents(memory,scope,path,*,repositories,enabled=False,limit=50,after_rowid=0):
    scope=LearningObjectives._scope(scope)
    if enabled is not True:
        return {"status":"disabled"}
    if not isinstance(repositories,(set,frozenset)) or not repositories or not repositories<=REPOSITORIES:
        raise ValueError("Explicit authorized repositories required")
    if type(limit) is not int or not 1<=limit<=100 or type(after_rowid) is not int or not 0<=after_rowid<2**63:
        raise ValueError("Invalid collection bounds")
    source=Path(path)
    if not source.is_absolute() or not source.is_file() or source.is_symlink() or source.resolve()!=source:
        raise ValueError("Local incident store unavailable")
    if source.resolve()==Path(memory.path).resolve():
        raise ValueError("Source must be a separate incident store")
    # No writable connection, schema migration, log access or network requests.
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        rows=db.execute("""SELECT rowid,repository,run_id,attempt,head_sha,conclusion
            FROM ci_incidents WHERE rowid>? ORDER BY rowid LIMIT ?""",(after_rowid,limit)).fetchall()
    store=ExperienceStore(memory)
    counts={"recorded":0,"duplicate":0,"skipped":0,"rejected":0}
    cursor=after_rowid
    for row in rows:
        repo,run,attempt,sha,conclusion=(row[k] for k in ("repository","run_id","attempt","head_sha","conclusion"))
        if repo not in repositories:
            counts["skipped"]+=1
        elif (type(run) is not int or run<=0 or type(attempt) is not int or attempt<=0
              or not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha)
              or conclusion not in OUTCOME):
            counts["rejected"]+=1
        else:
            ref=hashlib.sha256(json.dumps(["sentinel-incident-v1",repo,run,attempt,sha],separators=(",",":")).encode()).hexdigest()
            # Storage/capacity failures propagate. Caller must not advance cursor on failure.
            _,created=store.record(scope,source="sentinel",event_ref=ref,kind="ci_incident",outcome=OUTCOME[conclusion],enabled=True)
            counts["recorded" if created else "duplicate"]+=1
        cursor=row["rowid"]
    return {"status":"ok","examined":len(rows),"next_rowid":cursor,"more_possible":len(rows)==limit,**counts}
