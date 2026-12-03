"""Historical CI observations, separate from repair authorization and recovery."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from ci_sentinel import REPOSITORIES, FAILURES
from ci_sentinel_diagnostics import SHA

def observe(item, api):
    """Inspect the current GitHub run for the exact recorded incident.
    A newer successful attempt is an observation, never repair attribution.
    """
    try:
        repo, rid, attempt, sha = (item[k] for k in ("repository","run_id","attempt","head_sha"))
        if repo not in REPOSITORIES or type(rid) is not int or rid<=0 or type(attempt) is not int or attempt<=0 or not isinstance(sha,str) or not SHA.fullmatch(sha):
            return ("unverified",None)
        run=api.run(repo,rid)
        current=run["run_attempt"]
        if (run["id"]!=rid or run["repository"]["full_name"]!=repo or
            run["head_sha"]!=sha or run.get("head_repository",{}).get("full_name")!=repo or
            type(current) is not int or current<attempt):
            return ("unverified",None)
        if current==attempt:
            return ("failure_observed",current) if run["status"]=="completed" and run["conclusion"] in FAILURES else ("unverified",None)
        if run["status"]=="completed" and run["conclusion"]=="success":
            return ("newer_attempt_succeeded",current)
        return ("superseded_attempt",current)
    except Exception:
        return ("unverified",None)

class HistoricalEvidence:
    def __init__(self,path):
        self.path=str(path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS ci_historical_evidence (
                repository TEXT NOT NULL, run_id INTEGER NOT NULL, attempt INTEGER NOT NULL,
                head_sha TEXT NOT NULL, observation TEXT NOT NULL, observed_attempt INTEGER,
                checked_at TEXT NOT NULL, PRIMARY KEY(repository,run_id,attempt,head_sha))""")

    def reconcile(self,item,api):
        key=tuple(item[k] for k in ("repository","run_id","attempt","head_sha"))
        with closing(sqlite3.connect(self.path)) as db:
            if not db.execute("""SELECT 1 FROM ci_incidents WHERE repository=? AND run_id=?
                AND attempt=? AND head_sha=?""",key).fetchone():
                return "not_recorded"
        state,current=observe(item,api)
        checked=datetime.now(timezone.utc).isoformat()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""INSERT INTO ci_historical_evidence VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(repository,run_id,attempt,head_sha) DO UPDATE SET
                observation=excluded.observation, observed_attempt=excluded.observed_attempt,
                checked_at=excluded.checked_at
                WHERE ci_historical_evidence.checked_at<=excluded.checked_at
                AND (ci_historical_evidence.observed_attempt IS NULL OR
                     excluded.observed_attempt>=ci_historical_evidence.observed_attempt)
                """,(*key,state,current,checked))
        return state
