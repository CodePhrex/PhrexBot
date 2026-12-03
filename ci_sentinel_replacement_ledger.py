"""Append-only verified replacement observations; never changes repair state."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from ci_sentinel_replacement import verify_replacement

class ReplacementEvidence:
    def __init__(self,path):
        self.path=str(path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS ci_replacement_evidence (
                repository TEXT NOT NULL, run_id INTEGER NOT NULL, attempt INTEGER NOT NULL,
                head_sha TEXT NOT NULL, replacement_run_id INTEGER NOT NULL,
                replacement_attempt INTEGER NOT NULL, replacement_head_sha TEXT NOT NULL,
                workflow_id INTEGER NOT NULL, pr_number INTEGER NOT NULL, checked_at TEXT NOT NULL,
                PRIMARY KEY(repository,run_id,attempt,head_sha,replacement_run_id,replacement_attempt,replacement_head_sha))""")

    def reconcile(self,item,api,run_id,expected_sha,required_jobs):
        key=tuple(item[k] for k in ("repository","run_id","attempt","head_sha"))
        with closing(sqlite3.connect(self.path)) as db:
            if not db.execute("""SELECT 1 FROM ci_incidents WHERE repository=? AND run_id=?
                AND attempt=? AND head_sha=?""",key).fetchone():
                return "not_recorded"
        evidence=verify_replacement(item,api,run_id,expected_sha,required_jobs)
        if evidence is None:
            return "unverified"
        with closing(sqlite3.connect(self.path)) as db,db:
            cur=db.execute("""INSERT OR IGNORE INTO ci_replacement_evidence
                SELECT ?,?,?,?,?,?,?,?,?,? WHERE EXISTS
                (SELECT 1 FROM ci_incidents WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?)""",
                (*key,evidence["replacement_run_id"],evidence["replacement_attempt"],
                 evidence["replacement_head_sha"],evidence["workflow_id"],evidence["pr_number"],
                 datetime.now(timezone.utc).isoformat(),*key))
            if cur.rowcount:
                return "recorded"
            if not db.execute("SELECT 1 FROM ci_incidents WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?",key).fetchone():
                return "not_recorded"
            return "duplicate"
