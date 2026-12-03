"""Bounded notification reconciliation; reads recorded states, never runs repairs."""
import sqlite3
from contextlib import closing
from ci_sentinel_lifecycle import message
from ci_sentinel_lifecycle_outbox import LifecycleOutbox

def reconcile(path):
    """Capture current recorded states atomically, not a full transition history."""
    LifecycleOutbox(path)
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"ci_incidents","ci_repair"}.issubset(tables):
            return 0
        key="repository,run_id,attempt,head_sha"
        queries=[f"""SELECT r.repository,r.run_id,r.attempt,r.head_sha,r.state
            FROM ci_repair r JOIN ci_incidents i USING({key})
            WHERE r.state IN ('dispatched','blocked','uncertain','recovered')"""]
        if "ci_candidate_validation" in tables:
            queries.append(f"""SELECT v.repository,v.run_id,v.attempt,v.head_sha,v.disposition
                FROM ci_candidate_validation v JOIN ci_incidents i USING({key})
                JOIN ci_repair r USING({key})
                WHERE r.state='dispatched' AND v.disposition IN ('review_required','quarantined')""")
            queries.append(f"""SELECT v.repository,v.run_id,v.attempt,v.head_sha,
                CASE WHEN v.disposition='review_required' AND v.regression_status='passed'
                THEN 'regression_passed' ELSE 'unverified' END
                FROM ci_candidate_validation v JOIN ci_incidents i USING({key})
                JOIN ci_repair r USING({key}) WHERE r.state='dispatched'""")
        if "ci_replacement_evidence" in tables:
            queries.append(f"""SELECT DISTINCT v.repository,v.run_id,v.attempt,v.head_sha,
                'replacement_observed' AS event
                FROM ci_replacement_evidence v JOIN ci_incidents i USING({key})""")
        added=0
        for query in queries:
            # Explicit column aliases avoid SQLite subquery alias-list portability issues.
            query=query.replace("r.head_sha,r.state","r.head_sha,r.state AS event").replace(
                "v.head_sha,v.disposition","v.head_sha,v.disposition AS event").replace(
                "ELSE 'unverified' END","ELSE 'unverified' END AS event")
            rows=db.execute(f"""SELECT e.* FROM ({query}) e WHERE NOT EXISTS
                (SELECT 1 FROM ci_lifecycle_outbox o WHERE o.repository=e.repository
                AND o.run_id=e.run_id AND o.attempt=e.attempt AND o.head_sha=e.head_sha
                AND o.event=e.event) ORDER BY e.repository,e.run_id,e.attempt,e.head_sha LIMIT 200""").fetchall()
            for row in rows:
                if message(*row) is not None:
                    added+=db.execute("""INSERT OR IGNORE INTO ci_lifecycle_outbox
                        (repository,run_id,attempt,head_sha,event) VALUES(?,?,?,?,?)""",row).rowcount
        return added

def cycle(path,send):
    added=reconcile(path)
    return {"enqueued":added,"delivery":LifecycleOutbox(path).dispatch_one(send)}
