"""Durable review evidence; neither approval nor functional test success."""
import re
import sqlite3
import time
from contextlib import closing
from ci_sentinel import REPOSITORIES
from ci_sentinel_candidate_review import inspect_candidate

DIGEST = re.compile(r"^[a-f0-9]{64}$")

class ValidationLedger:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = str(path), clock
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS ci_candidate_validation (
                repository TEXT NOT NULL, run_id INTEGER NOT NULL,
                attempt INTEGER NOT NULL, head_sha TEXT NOT NULL,
                patch_sha256 TEXT, changed_files INTEGER,
                disposition TEXT NOT NULL, inspected_at REAL NOT NULL,
                regression_status TEXT NOT NULL DEFAULT 'unverified',
                PRIMARY KEY(repository,run_id,attempt,head_sha))""")

    def inspect(self, item, root, git, inspector=inspect_candidate):
        """Reinspect current patch; changed or unavailable evidence invalidates prior review."""
        key = tuple(item[k] for k in ("repository","run_id","attempt","head_sha"))
        if key[0] not in REPOSITORIES:
            return "blocked"
        evidence = inspector(item, root, git)
        valid = (isinstance(evidence, dict) and evidence.get("state") == "review_required"
                 and evidence.get("head_sha") == key[3]
                 and isinstance(evidence.get("patch_sha256"), str)
                 and DIGEST.fullmatch(evidence["patch_sha256"])
                 and type(evidence.get("changed_files")) is int
                 and evidence["changed_files"] > 0)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("""SELECT state,receipt FROM ci_repair WHERE
                repository=? AND run_id=? AND attempt=? AND head_sha=?""", key).fetchone()
            if current != ("dispatched", item.get("receipt")):
                valid = False
            previous = db.execute("""SELECT patch_sha256,disposition FROM ci_candidate_validation
                WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?""", key).fetchone()
            digest = evidence["patch_sha256"] if valid else None
            count = evidence["changed_files"] if valid else None
            # A changed or invalid candidate requires a fresh human disposition.
            # Reinspection alone never clears quarantine.
            state = "review_required" if valid else "quarantined"
            if previous and (previous[0] != digest or previous[1] == "quarantined"):
                state = "quarantined"
            db.execute("""INSERT INTO ci_candidate_validation
                (repository,run_id,attempt,head_sha,patch_sha256,changed_files,disposition,inspected_at,regression_status)
                VALUES(?,?,?,?,?,?,?,?,'unverified')
                ON CONFLICT(repository,run_id,attempt,head_sha) DO UPDATE SET
                patch_sha256=excluded.patch_sha256,changed_files=excluded.changed_files,
                disposition=excluded.disposition,inspected_at=excluded.inspected_at,
                regression_status='unverified'""",
                (*key,digest,count,state,self.clock()))
            return state
