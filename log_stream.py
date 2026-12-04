"""Opt-in, private-channel operational log forwarding."""
import os
import re
import json
import threading
import logging
from collections import Counter
from pathlib import Path
from runtime_paths import data_root
from runtime_logging import EVENTS

LINE = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) (INFO|WARNING|ERROR|CRITICAL|DEBUG) (.+)")
def log_payload(name, line):
    """Render only already-approved events; no expansion of forwarding scope."""
    from chroma import accent
    from visual_presentation import plain_sections, context
    if name not in ("runtime.log", "application.log") or not approved(line):
        raise ValueError("Unapproved operational log event")
    stamp, level, message = LINE.fullmatch(line).groups()
    if level in ("ERROR", "CRITICAL") or message in ("command denied", "Application runtime failed"):
        tone = "critical"
    elif message.startswith("Runtime exited with code ") and int(message.rsplit(" ", 1)[1]) != 0:
        tone = "critical"
    elif level == "WARNING" or message in ("natural intelligence unavailable", "Discovery notification unavailable"):
        tone = "warning"
    elif message in ("Application runtime starting", "Application runtime stopped", "Runtime launch requested") or message.startswith("Runtime exited with code "):
        tone = "transition"
    elif message == "authorized command received":
        tone = "operational"
    else:
        tone = "neutral"
    return accent({"text": name + " | " + line, "mrkdwn": False,
                   "unfurl_links": False, "unfurl_media": False,
                   "blocks": [*plain_sections(message), context(stamp + " | " + level + " | " + name)]}, tone)

def approved(line):
    m = LINE.fullmatch(line)
    if not m:
        return False
    msg = m[3]
    return msg in EVENTS or msg == "Runtime launch requested" or bool(re.fullmatch(r"Runtime exited with code -?\d{1,10}", msg))

def entries(folder):
    # A rename rotation during a scan can make a record appear twice or
    # disappear between suffixes. Reject unstable snapshots before checkpointing.
    paths = [folder / (name + suffix)
             for name in ("runtime.log", "application.log")
             for suffix in (".3", ".2", ".1", "")]
    def signature():
        result = []
        for path in paths:
            try:
                stat = path.stat()
                result.append((stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns))
            except FileNotFoundError:
                result.append(None)
        return result
    before = signature()
    result = {}
    for name in ("runtime.log", "application.log"):
        for suffix in (".3", ".2", ".1", ""):
            p = folder / (name + suffix)
            if p.is_file():
                counts = Counter()
                for record in p.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True):
                    # A concurrent writer may not have finished the final record.
                    # Never consume or forward an incomplete allowlisted prefix.
                    if not record.endswith("\n"):
                        continue
                    line = record.rstrip("\r\n")
                    if approved(line):
                        key = (line[:23], name, line)
                        counts[key] += 1
                        result[key] = max(result.get(key, 0), counts[key])
    if before != signature():
        raise RuntimeError("Log snapshot changed during scan")
    return sorted(key + (str(i).zfill(20),) for key, count in result.items()
                  for i in range(1, count + 1))

def scan_file_records(path):
    """Return complete allowlisted records with rename-stable file offsets.

    Identity is scoped to the lifetime of a file, not a global sequence.
    Callers must separately handle truncation, replacement and retention.
    """
    with path.open("rb") as stream:
        stat = os.fstat(stream.fileno())
        if not stat.st_ino:
            raise ValueError("File identity unavailable")
        identity = (stat.st_dev, stat.st_ino, getattr(stat, "st_birthtime_ns", stat.st_ctime_ns if os.name == "nt" else 0))
        while True:
            offset = stream.tell()
            raw = stream.readline()
            if not raw or not raw.endswith(b"\n"):
                break
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if approved(line):
                yield identity, offset, line


def record_identity(identity, offset, line):
    """Bind a record offset to its file identity and approved contents."""
    import hashlib
    return hashlib.sha256(json.dumps([list(identity), offset, line], separators=(",", ":")).encode()).hexdigest()


def snapshot_records(folder):
    """Reject changes to the entire rotation set during enumeration."""
    paths = [(name, folder / (name + suffix))
             for name in ("runtime.log", "application.log")
             for suffix in (".3", ".2", ".1", "")]
    def signature():
        values = []
        for _, path in paths:
            try:
                st = path.stat()
                values.append((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns))
            except FileNotFoundError:
                values.append(None)
        return values
    before = signature()
    result = {}
    for (name, path), sig in zip(paths, before):
        if sig is not None:
            for identity, offset, line in scan_file_records(path):
                key = record_identity(identity, offset, line)
                result[key] = (name, line)
    if before != signature():
        raise RuntimeError("Log snapshot changed during scan")
    return result


def save_checkpoint(checkpoint, row):
    tmp = checkpoint.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(row, f)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(checkpoint)
    # Persist the directory entry as well as file contents on POSIX.
    if os.name == "posix":
        fd = os.open(checkpoint.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def load_bound_checkpoint(checkpoint, team, channel):
    if not checkpoint.exists():
        return None
    state = json.loads(checkpoint.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("team") != team or state.get("channel") != channel:
        raise ValueError("Unbound or mismatched log checkpoint")
    cursor = state.get("cursor")
    if not isinstance(cursor, list) or len(cursor) not in (3, 4) or not all(isinstance(v, str) for v in cursor):
        raise ValueError("Invalid log checkpoint")
    if cursor != ["", "", ""] and (cursor[1] not in ("runtime.log", "application.log")
            or not approved(cursor[2]) or cursor[0] != cursor[2][:23]):
        raise ValueError("Invalid log checkpoint event")
    if len(cursor) == 4 and (not re.fullmatch(r"[0-9]{20}", cursor[3]) or int(cursor[3]) == 0):
        raise ValueError("Invalid event occurrence")
    return tuple(cursor)


MAX_CONSUMED = 250_000

def checkpoint_capacity(ids):
    """Expose capacity without deleting replay protection."""
    return "full" if len(ids) >= MAX_CONSUMED else "warning" if len(ids) >= MAX_CONSUMED * 0.8 else "ok"



def load_snapshot_checkpoint(checkpoint, team, channel):
    """Validate a versioned, destination-bound set of consumed record IDs."""
    if not checkpoint.exists():
        return None
    state = json.loads(checkpoint.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("team") != team or state.get("channel") != channel:
        raise ValueError("Unbound or mismatched log checkpoint")
    if "version" not in state:
        load_bound_checkpoint(checkpoint, team, channel)
        return None  # Conservative migration: baseline current snapshot.
    ids = state.get("consumed")
    if state["version"] != 2 or not isinstance(ids, list) or len(ids) > MAX_CONSUMED or any(not isinstance(i, str) or not re.fullmatch(r"[0-9a-f]{64}", i) for i in ids):
        raise ValueError("Invalid snapshot checkpoint")
    return set(ids)


def start_log_stream(client, team):
    stop = threading.Event()
    channel = os.getenv("PHREX_LOG_CHANNEL", "").strip()
    if channel != "C0CM8QC7601" or not team:
        return stop
    if not re.fullmatch(r"[CG][A-Z0-9]+", channel):
        return stop
    folder = data_root() / "logs"
    checkpoint = folder / ("slack-" + channel + ".json")
    last_capacity = None
    def persist(ids):
        if len(ids) > MAX_CONSUMED:
            raise ValueError("Checkpoint capacity reached; forwarding paused")
        save_checkpoint(checkpoint, {"team": team, "channel": channel, "version": 2, "consumed": sorted(ids)})
    def destination_verified():
        auth = client.auth_test()
        info = client.conversations_info(channel=channel)["channel"]
        return (auth["team_id"] == team and info.get("id") == channel
                and info.get("is_private") is True and info.get("is_member") is True
                and info.get("is_ext_shared") is False and info.get("is_shared") is False
                and info.get("is_archived") is False and info.get("name") == "phrex-logs")
    def run():
        nonlocal last_capacity
        while not stop.is_set():
            delay = 10
            try:
                if not destination_verified():
                    return
                rows = snapshot_records(folder)
                previous = load_snapshot_checkpoint(checkpoint, team, channel)
                if previous is None:
                    persist(set(rows))
                    stop.wait(delay)
                    continue
                capacity = checkpoint_capacity(previous)
                if capacity != last_capacity and capacity != "ok":
                    logging.getLogger("phrex.log_stream").warning("Log checkpoint capacity: %s", capacity)
                last_capacity = capacity
                pending = [key for key in rows if key not in previous]
                for key in pending[:25]:
                    if stop.is_set():
                        return
                    if not destination_verified():
                        return
                    consumed = previous | {key}
                    persist(consumed)
                    try:
                        name, line = rows[key]
                        client.chat_postMessage(channel=channel, **log_payload(name, line))
                    except Exception as exc:
                        response = getattr(exc, "response", None)
                        if response is not None and getattr(response, "status_code", None) == 429:
                            persist(previous)
                        raise
                    previous = consumed
                    if stop.wait(1.1):
                        return
            except Exception as exc:
                response = getattr(exc, "response", None)
                if response is not None and getattr(response, "status_code", None) == 429:
                    try:
                        delay = max(10, int(response.headers.get("Retry-After", 30)))
                    except (TypeError, ValueError, AttributeError):
                        delay = 30
                else:
                    delay = 30
            stop.wait(delay)
    threading.Thread(target=run, name="phrex-log-stream", daemon=True).start()
    return stop
