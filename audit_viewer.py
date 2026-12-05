"""Read-only local PAI console. Does not modify or forward audit records."""
import argparse
import json
import os
import re
import sys
import time
from collections import deque
from datetime import datetime
from runtime_paths import data_root

STYLES = {
    "resource_sample": ("PERF", "📊", "36"),
    "resource_monitor_started": ("SYS", "⚙️", "36"),
    "resource_warning": ("WARN", "🟡", "33"),
    "resource_critical": ("CRIT", "🚨", "31"),
    "resource_recovered": ("RECOVER", "✅", "32"),
    "resource_sampling_recovered": ("RECOVER", "✅", "32"),
    "provider_attempt_started": ("ROUTE", "🟣", "35"),
    "provider_attempt_completed": ("DONE", "✅", "32"),
    "provider_attempt_failed": ("ERROR", "🔴", "31"),
    "provider_model_selected": ("MODEL", "🧠", "35"),
    "provider_fallback": ("FALLBACK", "🟡", "33"),
    "command_received": ("CMD", "🔵", "36"),
    "workspace_authorization_granted": ("AUTH", "🔒", "35"),
    "workspace_authorization_denied": ("DENIED", "🚫", "31"),
    "slack_acknowledged": ("ACK", "📨", "36"),
    "slack_response_delivered": ("SENT", "✅", "32"),
    "execution_queued": ("QUEUE", "⏳", "33"),
    "queue_rejected": ("BUSY", "🟡", "33"),
    "execution_started": ("EXEC", "⚙️", "36"),
    "execution_completed": ("DONE", "✅", "32"),
    "execution_failed": ("ERROR", "🔴", "31"),
    "execution_cancelled": ("CANCEL", "🟡", "33"),
}

def safe(value, limit=100):
    return "".join(c if c.isprintable() else "?" for c in str(value if value is not None else "-"))[:limit]

def parse(line):
    try:
        obj = json.loads(line)
        if not isinstance(obj, dict) or obj.get("schema") != 1:
            return None
        if not isinstance(obj.get("event"), str) or not isinstance(obj.get("timestamp"), str):
            return None
        stamp = datetime.fromisoformat(obj["timestamp"])
        if stamp.tzinfo is None:
            return None
        return obj
    except (ValueError, TypeError, OverflowError):
        return None

def matches(obj, args):
    return all(not getattr(args, key) or obj.get(field) == getattr(args, key)
               for key, field in (("actor", "actor_id"), ("command", "command"), ("event", "event"), ("request", "request_id")))

def render(obj, *, color=False, emoji=False, utc=False):
    stamp = datetime.fromisoformat(obj["timestamp"])
    if not utc:
        stamp = stamp.astimezone()
    event = obj["event"]
    label, glyph, hue = STYLES.get(event, ("ERROR", "🔴", "31") if event.endswith("_failed") else ("EVENT", "⚪", "90"))
    tag = (glyph + " " if emoji else "") + label
    if color:
        tag = "\x1b[" + hue + "m" + tag + "\x1b[0m"
    fields = [stamp.isoformat(timespec="milliseconds"), tag, safe(event),
              "actor=" + safe(obj.get("actor_id")), "role=" + safe(obj.get("role")),
              "cmd=" + safe(obj.get("command")), "ref=" + safe(obj.get("request_id")),
              "elapsed=" + safe(obj.get("elapsed_ms")) + "ms"]
    for key in ("engine", "model", "failure_code", "duration_ms", "queue_ms", "cpu_percent", "memory_percent", "storage_percent", "resource", "utilization_percent"):
        if key in obj:
            fields.append(key + "=" + safe(obj[key]))
    params = obj.get("arguments")
    if isinstance(params, dict):
        for key in ("project", "days", "target_request", "mode"):
            if key in params:
                fields.append(key + "=" + safe(params[key]))
    return " | ".join(fields)

def read_batch(path, offset=0, tail=None):
    """Consume complete lines only. Return file identity, next offset and records."""
    with path.open("rb") as stream:
        stat = os.fstat(stream.fileno())
        identity = (stat.st_dev, stat.st_ino, getattr(stat, "st_birthtime_ns", stat.st_ctime_ns if os.name == "nt" else 0))
        stream.seek(offset if offset <= stat.st_size else 0)
        records = deque(maxlen=tail) if tail is not None else []
        while True:
            pos = stream.tell()
            line = stream.readline()
            if not line or not line.endswith(b"\n"):
                return identity, pos, records
            record = parse(line.decode("utf-8", errors="replace"))
            if record is not None:
                records.append(record)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tail", type=int, default=30)
    p.add_argument("--follow", action="store_true")
    p.add_argument("--actor")
    p.add_argument("--command")
    p.add_argument("--event")
    p.add_argument("--request")
    p.add_argument("--utc", action="store_true")
    p.add_argument("--plain", action="store_true")
    p.add_argument("--emoji", action="store_true")
    args = p.parse_args(argv)
    if not 1 <= args.tail <= 10000:
        p.error("--tail must be between 1 and 10000")
    path = data_root() / "logs" / "audit.jsonl"
    color = sys.stdout.isatty() and not args.plain and "NO_COLOR" not in os.environ
    identity, offset = None, 0
    first = True
    def show(records):
        for obj in records:
            if matches(obj, args):
                print(render(obj, color=color, emoji=args.emoji and not args.plain, utc=args.utc), flush=True)
    try:
        while True:
            try:
                if first:
                    identity, offset, records = read_batch(path, tail=args.tail)
                    first = False
                else:
                    with path.open("rb") as stream:
                        st = os.fstat(stream.fileno())
                        current = (st.st_dev, st.st_ino, getattr(st, "st_birthtime_ns", st.st_ctime_ns if os.name == "nt" else 0))
                    if current != identity or st.st_size < offset:
                        print("[Audit file rotated or replaced; live view resumed. Inspect archived files for missed events.]", file=sys.stderr)
                        offset = 0
                    new_identity, next_offset, records = read_batch(path, offset)
                    if new_identity != current:
                        time.sleep(0.2)
                        continue
                    identity, offset = new_identity, next_offset
                show(records)
            except FileNotFoundError:
                if not args.follow:
                    print("Audit journal not created yet.", file=sys.stderr)
                    return 1
            except PermissionError:
                print("Audit journal access denied. Use an authorized account.", file=sys.stderr)
                return 1
            if not args.follow:
                return 0
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
