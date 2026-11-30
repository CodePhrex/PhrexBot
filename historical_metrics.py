"""Bounded, content-free inference history."""
import sqlite3
import math
import time
from contextlib import closing
from statistics import median

ENGINES = ("Neural Cloud", "Neural Core", "Neural Lite", "Groq", "Gemini", "OpenRouter", "Cerebras")
RETENTION = 30 * 86400
MAX_ROWS = 100000

class History:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = path, clock

    def record(self, engine, success, elapsed):
        if engine not in ENGINES or type(success) is not bool or type(elapsed) is not int or not 0 <= elapsed <= 86400000:
            raise ValueError("Invalid metric")
        now = int(self.clock())
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS inference (id INTEGER PRIMARY KEY, stamp INTEGER NOT NULL, engine TEXT NOT NULL, success INTEGER NOT NULL, elapsed INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS inference_stamp ON inference(stamp)")
            db.execute("INSERT INTO inference(stamp,engine,success,elapsed) VALUES(?,?,?,?)", (now,engine,int(success),elapsed))
            db.execute("DELETE FROM inference WHERE stamp < ?", (now-RETENTION,))
            db.execute("DELETE FROM inference WHERE id <= (SELECT id FROM inference ORDER BY id DESC LIMIT 1 OFFSET ?)", (MAX_ROWS,))

    def summary(self, days=7):
        if days not in (1,7,30):
            raise ValueError("Unsupported interval")
        now = int(self.clock())
        with closing(sqlite3.connect(self.path, timeout=1)) as db:
            rows = db.execute("SELECT engine,success,elapsed FROM inference WHERE stamp BETWEEN ? AND ? ORDER BY elapsed LIMIT ?", (now-days*86400,now,MAX_ROWS)).fetchall()
        result = {}
        for engine in ENGINES:
            samples = [(ok,ms) for name,ok,ms in rows if name == engine]
            if samples:
                times = [ms for _,ms in samples]
                n = len(times)
                result[engine] = dict(attempts=n, successes=sum(ok for ok,_ in samples), mean_ms=sum(times)//n, median_ms=median(times), p95_ms=times[math.ceil(n*.95)-1])
        return result
