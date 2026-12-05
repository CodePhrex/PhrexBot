"""Explicit opt-in memory commands; never route knowledge to inference."""
import os
import re
import sqlite3
from pathlib import Path
from neural_memory import NeuralMemory

ACTIONS = {"teach", "remember", "recall", "knowledge", "memory", "forget", "correct", "ingest", "documents", "inbox", "search", "learn", "master", "brilliance", "nexus", "experience"}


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
    if action in {"learn", "master", "brilliance"} and os.getenv("PHREX_LEARNING_OBJECTIVES_ENABLED") != "1":
        return "Learning objectives disabled."
    if action == "nexus" and os.getenv("PHREX_NEXUS_ENABLED") != "1":
        return "Neural Nexus disabled."
    if action == "experience" and os.getenv("PHREX_EXPERIENCE_ENABLED") != "1":
        return "Experiential Intelligence disabled."
    try:
        memory = NeuralMemory(path)
        scope = team + ":" + user
        if action == "experience":
            from experience_commands import experience_command
            return experience_command(memory,scope,arg)
        if action == "nexus":
            from nexus_commands import nexus_command
            return nexus_command(memory,scope,arg)
        if action in {"master","brilliance"}:
            from brilliance_unified import unified
            return unified(memory,scope,action,arg)
        if action == "learn":
            if arg.lower().split()[:1] in [["candidates"], ["review"], ["approve"], ["reject"], ["sources"]]:
                from research_commands import research_command
                return research_command(memory, arg, body, team, administrators)
            if arg.lower().split()[:1] == ["assess"]:
                from brilliance_assessment import assessment_report
                return assessment_report(memory, scope, arg)
            if arg.lower().split()[:1] == ["verify"]:
                from brilliance_evidence import comparison_report
                return comparison_report(memory, scope, arg)
            if arg.lower().split()[:1] == ["coverage"]:
                from brilliance_coverage import coverage_report
                return coverage_report(memory, scope, arg)
            if arg.lower().split()[:1] == ["enroll"]:
                from brilliance_enrollment import enrollment_command
                return enrollment_command(memory, scope, arg)
            if arg.lower().split()[:1] == ["plan"]:
                from brilliance_curriculum import preview
                return preview(arg[4:].strip())
            from learning_objectives import LearningObjectives
            jobs = LearningObjectives(memory)
            if arg.lower() in ("", "status"):
                from learning_status import inventory
                rows = inventory(memory, scope, limit=100)
                states = ("queued", "running", "retry", "exhausted", "quarantined", "published", "rejected", "cancelled", "completed_without_candidate")
                return "Learning objectives: " + "; ".join(str(sum(r["state"] == s for r in rows)) + " " + s for s in states) + ". Research execution " + ("configured; runtime unverified." if os.getenv("PHREX_RESEARCH_EXECUTION_ENABLED") == "1" else "unavailable.")
            if arg.lower() == "history":
                from learning_status import inventory
                rows = inventory(memory, scope, limit=10)
                return ("Learning objectives:\n" + "\n".join(r["id"] + " | " + r["state"] + " | " + r["subject"][:100] for r in rows)) if rows else "No learning objectives."
            match = re.fullmatch(r"cancel ([a-f0-9]{32})", arg)
            if match:
                return "Learning objective cancelled." if jobs.cancel(scope, match[1]) else "Learning objective unavailable."
            if arg.lower().split()[0] in {"cancel", "pause", "resume", "history", "status"}:
                return "Usage: /phrex learn subject, status, history, or cancel ID. Research execution unavailable."
            ident, created = jobs.queue(scope, arg)
            return ("Learning objective queued. ID " if created else "Learning objective already queued. ID ") + ident
        if action == "search":
            if os.getenv("PHREX_MEMORY_SEARCH_ENABLED") != "1":
                return "Neural Memory search disabled."
            if not arg:
                return "Usage: /phrex search subject"
            from knowledge_retrieval import KnowledgeRetrieval
            rows = KnowledgeRetrieval(memory).search(scope, arg, limit=3, budget=1200)
            return ("Neural Memory: ranked matches\n" + "\n".join(
                row["id"] + " | " + row["subject"][:100] + "\n" + row["content"][:500]
                for row in rows)) if rows else "Neural Memory: no matching entries."
        if action in {"ingest", "documents", "inbox"}:
            from document_ingestion import DocumentIngestion
            # Each administrator receives a distinct OS-provisioned inbox.
            root = os.getenv("PHREX_MEMORY_INBOX", "")
            if not root or not Path(root).is_absolute() or os.getenv("PHREX_DOCUMENT_INGESTION_ENABLED") != "1":
                return "Document ingestion disabled."
            if not re.fullmatch(r"[A-Z0-9]{1,64}", team) or not re.fullmatch(r"[A-Z0-9]{1,64}", user):
                return "Invalid identity."
            inbox = Path(root) / team / user
            for directory in (Path(root), Path(root) / team, inbox):
                info = directory.lstat()
                import stat
                if not stat.S_ISDIR(info.st_mode) or directory.is_symlink() or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                    return "Document inbox unavailable."
            documents = DocumentIngestion(memory, inbox)
            if action == "inbox" or (action == "ingest" and arg.lower() == "status"):
                return "Document inbox configured. Import UTF-8 text using /phrex ingest filename."
            if action == "ingest":
                if not arg:
                    return "Usage: /phrex ingest filename"
                result = documents.ingest(scope, user, arg)
                return "Document " + result["status"] + ". ID " + result["document_id"] + "; new chunks: " + str(result["chunks"])
            if arg.lower() in {"", "history"}:
                rows = documents.inventory(scope, limit=10)
                return ("Neural Memory documents:\n" + "\n".join(row["document_id"] + " | " + row["filename"][:100] for row in rows)) if rows else "No imported documents."
            match = re.fullmatch(r"remove ([a-f0-9]{32}) confirm", arg)
            if match:
                return "Document knowledge removed; source file retained." if documents.remove(scope, match[1]) else "Document unavailable."
            return "Usage: /phrex documents [history or remove ID confirm]"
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
