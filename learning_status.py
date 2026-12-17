"""Read-only effective learning state, including acquisition and review outcomes."""
import time
from learning_objectives import LearningObjectives
from research_publication import ResearchPublication

def inventory(memory,scope,limit=20):
    scope=LearningObjectives._scope(scope)
    if type(limit) is not int or not 1<=limit<=100:
        raise ValueError("Invalid inventory limit")
    ResearchPublication(memory)
    with memory._db() as db:
        return [dict(r) for r in db.execute("""SELECT o.id,o.subject,
            CASE WHEN r.decision='approved' THEN 'published'
                 WHEN r.decision='rejected' THEN 'rejected'
                 WHEN o.state='cancelled' THEN 'cancelled'
                 WHEN c.id IS NOT NULL THEN 'quarantined'
                 WHEN l.outcome='completed' THEN 'completed_without_candidate'
                 WHEN l.outcome='exhausted' OR (l.outcome='leased' AND l.attempts>=3 AND l.expires_at<=?) THEN 'exhausted'
                 WHEN l.outcome='leased' AND l.expires_at>? THEN 'running'
                 WHEN l.outcome IN ('leased','retry') THEN 'retry'
                 ELSE 'queued' END AS state,
            COALESCE(l.attempts,0) AS attempts
            FROM learning_objectives o
            LEFT JOIN learning_leases l ON l.objective_id=o.id AND l.scope=o.scope
            LEFT JOIN research_candidates c ON c.objective_id=o.id AND c.scope=o.scope
            LEFT JOIN research_reviews r ON r.candidate_id=c.id AND r.scope=c.scope
            WHERE o.scope=? ORDER BY o.created_at DESC,o.id LIMIT ?""",(time.time(),time.time(),scope,limit))]
