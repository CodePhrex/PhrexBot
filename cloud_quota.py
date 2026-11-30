"""Persistent conservative request reservations; not a billing guarantee."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

class CloudQuota:
    def __init__(self, path, requests_per_day, reserved_tokens_per_day):
        self.path = path
        self.requests = requests_per_day
        self.tokens = reserved_tokens_per_day

    def reserve(self):
        day = datetime.now(timezone.utc).date().isoformat()
        try:
            with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS quota(day TEXT PRIMARY KEY, requests INTEGER NOT NULL, tokens INTEGER NOT NULL)")
                row = db.execute("SELECT requests,tokens FROM quota WHERE day=?", (day,)).fetchone() or (0,0)
                if any(type(v) is not int or v < 0 for v in row):
                    raise RuntimeError("Cloud quota unavailable")
                if row[0] >= self.requests or row[1] + 512 > self.tokens:
                    raise RuntimeError("Cloud quota exhausted")
                db.execute("INSERT INTO quota VALUES(?,?,?) ON CONFLICT(day) DO UPDATE SET requests=excluded.requests,tokens=excluded.tokens", (day,row[0]+1,row[1]+512))
        except sqlite3.Error:
            raise RuntimeError("Cloud quota unavailable") from None

    def snapshot(self):
        day = datetime.now(timezone.utc).date().isoformat()
        try:
            with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS quota(day TEXT PRIMARY KEY, requests INTEGER NOT NULL, tokens INTEGER NOT NULL)")
                requests, tokens = db.execute("SELECT requests,tokens FROM quota WHERE day=?", (day,)).fetchone() or (0,0)
                if type(requests) is not int or type(tokens) is not int or min(requests,tokens) < 0:
                    raise ValueError("Invalid quota counters")
                return dict(day=day, requests=requests, reserved_tokens=tokens, remaining_requests=max(0,self.requests-requests), remaining_reserved_tokens=max(0,self.tokens-tokens))
        except (sqlite3.Error, ValueError):
            raise RuntimeError("Cloud quota unavailable") from None
