"""Host-owned, read-only status metadata. Never initialize/migrate the memory DB."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from time import time, monotonic

from brilliance_curriculum import LINUX
from standalone_commands import CommandResult
from standalone_knowledge_policy import ACTIONS

FLAGS = {
    "knowledge-nexus-status": "PHREX_NEXUS_ENABLED",
    "knowledge-learning-status": "PHREX_LEARNING_OBJECTIVES_ENABLED",
    "knowledge-brilliance-status": "PHREX_LEARNING_OBJECTIVES_ENABLED",
}
TITLES = {
    "knowledge-memory-status": "PHREX | Neural Memory",
    "knowledge-nexus-status": "PHREX | Neural Nexus",
    "knowledge-learning-status": "PHREX | Learning objectives",
    "knowledge-brilliance-status": "PHREX | Brilliance",
}
STATES = ("queued", "running", "retry", "exhausted", "quarantined", "published",
          "rejected", "cancelled", "completed_without_candidate")

def make_status(path, scope, env, *, clock=time):
    if type(scope) is not str or not re.fullmatch(r"[A-Z0-9]{1,64}:[A-Z0-9]{1,64}", scope):
        raise ValueError("Invalid knowledge scope")
    root = Path(path) if path else None

    def learning(db):
        now = clock()
        # Same effective state precedence as learning_status.inventory, but no
        # constructor, migration, candidate content or knowledge content access.
        return db.execute("""SELECT o.subject,
            CASE WHEN r.decision='approved' THEN 'published'
                 WHEN r.decision='rejected' THEN 'rejected'
                 WHEN o.state='cancelled' THEN 'cancelled'
                 WHEN c.id IS NOT NULL THEN 'quarantined'
                 WHEN l.outcome='completed' THEN 'completed_without_candidate'
                 WHEN l.outcome='exhausted' OR (l.outcome='leased' AND l.attempts>=3 AND l.expires_at<=?) THEN 'exhausted'
                 WHEN l.outcome='leased' AND l.expires_at>? THEN 'running'
                 WHEN l.outcome IN ('leased','retry') THEN 'retry'
                 ELSE 'queued' END AS state
            FROM learning_objectives o
            LEFT JOIN learning_leases l ON l.objective_id=o.id AND l.scope=o.scope
            LEFT JOIN research_candidates c ON c.objective_id=o.id AND c.scope=o.scope
            LEFT JOIN research_reviews r ON r.candidate_id=c.id AND r.scope=c.scope
            WHERE o.scope=? ORDER BY o.created_at DESC,o.id LIMIT 101""", (now, now, scope)).fetchall()

    def count(db, query):
        return db.execute(query, (scope,)).fetchone()[0]

    def snapshot(action):
        if action not in ACTIONS:
            return CommandResult("denied", "PHREX | Knowledge status", "critical", "Status operation not authorized.")
        title = TITLES[action]
        flag = FLAGS.get(action)
        if flag and env.get(flag) != "1":
            return CommandResult("unavailable", title, "warning", "Feature disabled by the service administrator.")
        if root is None or not root.is_absolute():
            return CommandResult("unavailable", title, "warning", "Neural Memory storage not configured.")
        try:
            # URI mode=ro cannot create a new DB. query_only adds a second
            # write barrier. Do not use NeuralMemory/NeuralNexus constructors.
            with closing(sqlite3.connect(root.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
                db.execute("PRAGMA query_only=ON")
                deadline = monotonic() + 3
                db.set_progress_handler(lambda: int(monotonic() >= deadline), 1000)
                db.execute("BEGIN")
                if action == "knowledge-memory-status":
                    text = "Neural Memory: " + str(count(db, "SELECT COUNT(*) FROM knowledge WHERE scope=?")) + " personal entries."
                elif action == "knowledge-nexus-status":
                    edges = count(db, "SELECT COUNT(*) FROM nexus_edges WHERE scope=?")
                    evidence = count(db, "SELECT COUNT(*) FROM nexus_evidence WHERE scope=?")
                    text = f"{edges} stored asserted relationships; {evidence} evidence attachments. Not verified facts."
                else:
                    rows = learning(db)
                    if len(rows) > 100:
                        raise ValueError("Scope exceeds status budget")
                    if action == "knowledge-learning-status":
                        text = "Learning objectives: " + "; ".join(f"{sum(r[1] == state for r in rows)} {state}" for state in STATES)
                        text += ". Research execution " + ("configured; runtime unverified." if env.get("PHREX_RESEARCH_EXECUTION_ENABLED") == "1" else "unavailable.")
                    else:
                        by_subject = {}
                        for subject, state in rows:
                            by_subject.setdefault(subject.casefold(), state)
                        items = [item.casefold() for _, objectives in LINUX for item in objectives]
                        enrolled = [by_subject[item] for item in items if item in by_subject]
                        text = (f"Linux curriculum: {len(LINUX)} domains; {len(items)} objectives.\n"
                                f"{len(enrolled)} enrolled; {enrolled.count('published')} historically published; "
                                f"{enrolled.count('quarantined')} quarantined.\n"
                                "Evidence retention, retrieval assessment and mastery are not verified by this status.")
        except (OSError, sqlite3.Error, ValueError, AttributeError):
            return CommandResult("unavailable", title, "warning", "Status storage unavailable or schema not initialized.")
        return CommandResult("ok", title, "operational", text)
    return snapshot
