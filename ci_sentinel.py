"""Authenticated GitHub CI incident ingress. No privileged execution."""
import hashlib
import hmac
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

REPOSITORIES = frozenset("CodePhrex/"+name for name in (
    "PhrexDNA", "DroidLab", "Astralis", "PhrexNet", "PhrexBot", "LotteryIntelligence"
))
FAILURES = frozenset(("failure", "timed_out", "startup_failure", "action_required"))
MAX_BODY = 2 * 1024 * 1024


class Rejected(ValueError):
    pass


def parse_event(body, headers, secret, allowed=REPOSITORIES):
    """Return normalized failure or None. Authenticate before parsing."""
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise Rejected("webhook secret must contain at least 32 bytes")
    if not isinstance(body, bytes) or len(body) > MAX_BODY:
        raise Rejected("invalid body")
    headers = {k.lower(): v for k, v in headers.items()}
    signature = headers.get("x-hub-signature-256", "")
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not isinstance(signature, str) or not hmac.compare_digest(signature, expected):
        raise Rejected("invalid signature")
    if headers.get("x-github-event") != "workflow_run":
        return None
    try:
        payload = json.loads(body)
        if payload["action"] != "completed":
            return None
        repo = payload["repository"]["full_name"]
        run = payload["workflow_run"]
        if repo not in allowed or run["status"] != "completed":
            return None
        if run["conclusion"] not in FAILURES:
            return None
        run_id, attempt, sha = run["id"], run["run_attempt"], run["head_sha"]
        if type(run_id) is not int or run_id <= 0 or type(attempt) is not int or attempt <= 0:
            raise Rejected("invalid run identity")
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise Rejected("invalid head SHA")
        return {"repository": repo, "run_id": run_id, "attempt": attempt,
                "head_sha": sha, "conclusion": run["conclusion"]}
    except (KeyError, TypeError, AttributeError, UnicodeError, json.JSONDecodeError) as exc:
        raise Rejected("malformed event") from exc


class IncidentStore:
    """Persistent idempotent queue. Each operation uses its own connection."""
    def __init__(self, path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS ci_incidents (
                repository TEXT NOT NULL, run_id INTEGER NOT NULL,
                attempt INTEGER NOT NULL, head_sha TEXT NOT NULL,
                conclusion TEXT NOT NULL, received_at TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending',
                PRIMARY KEY(repository,run_id,attempt,head_sha))""")

    def ingest(self, body, headers, secret, allowed=REPOSITORIES):
        incident = parse_event(body, headers, secret, allowed)
        if incident is None:
            return "ignored"
        with closing(sqlite3.connect(self.path)) as db, db:
            cursor = db.execute("""INSERT OR IGNORE INTO ci_incidents
                (repository,run_id,attempt,head_sha,conclusion,received_at)
                VALUES (?,?,?,?,?,?)""",
                (incident["repository"], incident["run_id"], incident["attempt"],
                 incident["head_sha"], incident["conclusion"],
                 datetime.now(timezone.utc).isoformat()))
            return "accepted" if cursor.rowcount == 1 else "duplicate"

    def pending(self, limit=100):
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("invalid limit")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(
                "SELECT * FROM ci_incidents WHERE state='pending' ORDER BY received_at,repository,run_id LIMIT ?", (limit,))]
