"""Read-only, content-free latest local timing report."""
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from timing_history import RETENTION

def timing_report(path, clock=time.time):
    lines = ["PHREX | Inference timing"]
    if not path.is_file():
        return lines[0] + "\nNo timing observations recorded."
    now = int(clock())
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=1)) as db:
        for tier in ("Neural Lite", "Neural Core"):
            row = db.execute("SELECT stamp,total_ns,load_ns,prompt_ns,generation_ns,tokens,reason FROM timing WHERE tier=? AND stamp BETWEEN ? AND ? ORDER BY id DESC LIMIT 1", (tier,now-RETENTION,now)).fetchone()
            if row is None:
                lines.append(tier + ": no recent observations")
                continue
            stamp,total,load,prompt,generation,tokens,reason = row
            def valid(v):
                return type(v) is int and 0 <= v <= 10**15
            def ms(v):
                return f"{v/1000000:.1f}ms" if valid(v) else "unavailable"
            lines.append(tier + " | " + datetime.fromtimestamp(stamp,timezone.utc).isoformat())
            lines.append(f"Total {ms(total)}; load {ms(load)}; prompt {ms(prompt)}; generation {ms(generation)}")
            rate = tokens*1e9/generation if valid(tokens) and valid(generation) and generation>=1000000 else None
            lines.append(f"Tokens: {tokens if valid(tokens) else 'unavailable'}; throughput: {f'{rate:.1f} tokens/s' if rate is not None and rate<=100000 else 'unavailable'}; completion: {reason if reason in ('stop','length') else 'unknown'}")
    return "\n".join(lines)
