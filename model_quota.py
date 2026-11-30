"""Persistent rolling chat reservations; not a billing guarantee."""
import sqlite3
import time
from contextlib import closing
from groq_registry import require_model

class ModelQuotaExhausted(RuntimeError):
    pass

class ModelQuota:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = path, clock

    def reserve(self, model, tokens=512):
        require_model(model, "chat")
        if type(tokens) is not int or not 1 <= tokens <= 6400:
            raise ValueError("Invalid token reservation")
        now = int(self.clock())
        try:
            with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS reservations(model TEXT NOT NULL, stamp INTEGER NOT NULL, tokens INTEGER NOT NULL CHECK(tokens>0))")
                db.execute("CREATE INDEX IF NOT EXISTS reservations_model_stamp ON reservations(model,stamp)")
                latest = db.execute("SELECT MAX(stamp) FROM reservations").fetchone()[0]
                if latest is not None and latest > now:
                    raise RuntimeError("Quota clock moved backward")
                for window, requests, budget in ((60,24,6400),(86400,800,160000)):
                    count, used = db.execute("SELECT COUNT(*),COALESCE(SUM(tokens),0) FROM reservations WHERE model=? AND stamp>?",(model,now-window)).fetchone()
                    if count >= requests or used + tokens > budget:
                        raise ModelQuotaExhausted("Model quota exhausted")
                db.execute("INSERT INTO reservations VALUES(?,?,?)",(model,now,tokens))
                db.execute("DELETE FROM reservations WHERE stamp<=?",(now-86400,))
        except sqlite3.Error:
            raise RuntimeError("Model quota unavailable") from None

    def snapshot(self, model):
        """Read existing reservations without creating or modifying a database."""
        from pathlib import Path
        require_model(model, "chat")
        now = int(self.clock())
        path = Path(self.path).resolve()
        if not path.is_file():
            return None
        try:
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=2)) as db:
                db.execute("BEGIN")
                latest = db.execute("SELECT MAX(stamp) FROM reservations").fetchone()[0]
                if latest is not None and latest > now:
                    raise RuntimeError("Quota clock moved backward")
                result = {}
                for label, window, requests, budget in (("minute",60,24,6400),("day",86400,800,160000)):
                    count, used = db.execute("SELECT COUNT(*),COALESCE(SUM(tokens),0) FROM reservations WHERE model=? AND stamp>?",(model,now-window)).fetchone()
                    result[label] = dict(requests=count, reserved_tokens=used,
                                         remaining_requests=max(0,requests-count),
                                         remaining_tokens=max(0,budget-used))
                return result
        except sqlite3.Error:
            raise RuntimeError("Model quota unavailable") from None
