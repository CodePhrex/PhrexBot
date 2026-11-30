"""Bounded local inference timing, without request or response content."""
import sqlite3
import time
from contextlib import closing

FIELDS = ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration", "eval_count")
MAX_ROWS = 100000
RETENTION = 30 * 86400

class TimingHistory:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = path, clock

    def record(self, payload, lightweight):
        if not isinstance(payload, dict) or type(lightweight) is not bool:
            return
        values = [payload.get(k) for k in FIELDS]
        values = [v if type(v) is int and 0 <= v <= 10**15 else None for v in values]
        if values[0] is None:
            return
        reason = payload.get("done_reason")
        reason = reason if reason in ("stop", "length") else "unknown"
        now = int(self.clock())
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS timing (id INTEGER PRIMARY KEY, stamp INTEGER NOT NULL, tier TEXT NOT NULL, total_ns INTEGER, load_ns INTEGER, prompt_ns INTEGER, generation_ns INTEGER, tokens INTEGER, reason TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS timing_stamp ON timing(stamp)")
            db.execute("INSERT INTO timing(stamp,tier,total_ns,load_ns,prompt_ns,generation_ns,tokens,reason) VALUES(?,?,?,?,?,?,?,?)", (now, "Neural Lite" if lightweight else "Neural Core", *values, reason))
            db.execute("DELETE FROM timing WHERE stamp < ?", (now-RETENTION,))
            db.execute("DELETE FROM timing WHERE id <= (SELECT id FROM timing ORDER BY id DESC LIMIT 1 OFFSET ?)", (MAX_ROWS,))
