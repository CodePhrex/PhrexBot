"""Explicit opt-in memory commands; never route knowledge to inference."""
import os
import re
import sqlite3
from pathlib import Path
from neural_memory import NeuralMemory

ACTIONS = {"teach", "remember", "recall", "knowledge", "memory", "forget", "correct"}


def memory_command(question, body, team, administrators):
    parts = question.strip().split(maxsplit=1)
    action = parts[0].lower() if parts else ""
    arg = parts[1].strip() if len(parts) == 2 else ""
    if action not in ACTIONS:
        return None
    user = body.get("user_id")
    if not team or body.get("team_id") != team or not user or user not in administrators:
        return "Administrator access required."
    path = os.getenv("PHREX_MEMORY_DB", "")
    if not path or not Path(path).is_absolute():
        return "Neural Memory disabled: absolute PHREX_MEMORY_DB required."
    try:
        memory = NeuralMemory(path)
        scope = team + ":" + user
        if action in {"teach", "remember"}:
            subject, sep, content = arg.partition("|")
            if not sep:
                return "Usage: /phrex " + action + " subject | information"
            ident = memory.teach(scope, user, subject, content)
            return "Neural Memory: saved. ID " + ident
        if action == "correct":
            ident, sep, content = arg.partition("|")
            if not sep or not re.fullmatch(r"[a-f0-9]{32}", ident.strip()):
                return "Usage: /phrex correct ID | replacement information"
            return "Neural Memory: corrected." if memory.correct(scope, user, ident.strip(), content) else "Neural Memory: entry unavailable."
        if action == "forget":
            ident, _, confirmation = arg.partition(" ")
            if not re.fullmatch(r"[a-f0-9]{32}", ident) or confirmation.strip() != "confirm":
                return "Usage: /phrex forget ID confirm"
            return "Neural Memory: removed from active database." if memory.forget(scope, ident) else "Neural Memory: entry unavailable."
        if action == "recall":
            if not arg:
                return "Usage: /phrex recall subject"
            rows = memory.recall(scope, arg, limit=3)
            return ("Neural Memory: matching entries\n" + "\n".join(
                row["id"] + " | " + row["subject"][:100] + "\n" + row["content"][:500]
                for row in rows)) if rows else "Neural Memory: no matching entries."
        if (action == "knowledge" and not arg) or (action == "memory" and arg.lower() == "status"):
            return "Neural Memory: " + str(memory.count(scope)) + " personal entries."
        return "Usage: /phrex knowledge or /phrex memory status"
    except (ValueError, OSError, sqlite3.Error):
        return "Neural Memory: request invalid or storage unavailable."
