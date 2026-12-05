"""Explicit local ingestion of UTF-8 text. Documents are untrusted data."""
import hashlib
import os
import sqlite3
import stat
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from neural_memory import NeuralMemory

MAX_BYTES = 256 * 1024
MAX_CHARS = 16000
SUPPORTED = {".txt", ".md", ".csv", ".json", ".log"}


class DocumentIngestion:
    """Caller must authorize scope and secure the inbox/database with OS ACLs."""

    def __init__(self, memory, inbox):
        self.memory = memory
        self.inbox = Path(inbox)
        if not self.inbox.is_absolute():
            raise ValueError("Absolute inbox path required")
        if not self.inbox.is_dir() or self.inbox.is_symlink():
            raise ValueError("Existing non-symlink inbox required")
        self.inbox = self.inbox.resolve(strict=True)
        with memory._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS ingested_documents (
                scope TEXT NOT NULL, digest TEXT NOT NULL, filename TEXT NOT NULL,
                entry_id TEXT NOT NULL, ingested_at TEXT NOT NULL,
                PRIMARY KEY(scope, digest))""")

    def ingest(self, scope, actor, filename):
        scope = NeuralMemory._validate(scope, 256)
        actor = NeuralMemory._validate(actor, 256)
        filename = NeuralMemory._validate(filename, 200)
        if (filename in {".", ".."} or any(c in filename for c in "/\\:") or
                Path(filename).suffix.lower() not in SUPPORTED):
            raise ValueError("Unsupported filename or format")
        path = self.inbox / filename
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or path.is_symlink() or
                getattr(info, "st_file_attributes", 0) &
                getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
            raise ValueError("Regular non-linked file required")
        if info.st_size > MAX_BYTES:
            raise ValueError("Document too large")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as handle:
            opened = os.fstat(handle.fileno())
            if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(info, opened):
                raise ValueError("File changed before open")
            raw = handle.read(MAX_BYTES + 1)
            after = os.fstat(handle.fileno())
        if len(raw) > MAX_BYTES or opened.st_size != after.st_size or opened.st_mtime_ns != after.st_mtime_ns:
            raise ValueError("Document changed or exceeded size limit")
        content = raw.decode("utf-8-sig").strip()
        if "\x00" in content or not content:
            raise ValueError("Nonempty text required")
        digest = hashlib.sha256(raw).hexdigest()
        chunks = [content[i:i+MAX_CHARS] for i in range(0, len(content), MAX_CHARS)]
        now = datetime.now(timezone.utc).isoformat()
        with self.memory._db() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT entry_id FROM ingested_documents WHERE scope=? AND digest=?",
                (scope, digest)).fetchone()
            if existing:
                return {"status": "duplicate", "document_id": existing[0], "chunks": 0}
            document_id = uuid4().hex
            for i, chunk in enumerate(chunks):
                db.execute("INSERT INTO knowledge VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (uuid4().hex, scope, actor, filename, chunk,
                            f"document:{document_id}:{i+1}/{len(chunks)}", now))
            db.execute("INSERT INTO ingested_documents VALUES (?, ?, ?, ?, ?)",
                       (scope, digest, filename, document_id, now))
        return {"status": "ingested", "document_id": document_id, "chunks": len(chunks)}

    def inventory(self, scope, limit=20):
        scope = NeuralMemory._validate(scope, 256)
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("Invalid inventory limit")
        with self.memory._db() as db:
            return [dict(row) for row in db.execute(
                "SELECT entry_id AS document_id, filename, ingested_at FROM ingested_documents WHERE scope=? ORDER BY ingested_at DESC, entry_id LIMIT ?",
                (scope, limit))]

    def remove(self, scope, document_id):
        scope = NeuralMemory._validate(scope, 256)
        document_id = NeuralMemory._validate(document_id, 32)
        if len(document_id) != 32 or any(c not in "0123456789abcdef" for c in document_id):
            raise ValueError("Invalid document ID")
        with self.memory._db() as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            found = db.execute("SELECT 1 FROM ingested_documents WHERE scope=? AND entry_id=?",
                               (scope, document_id)).fetchone()
            if not found:
                return False
            db.execute("DELETE FROM knowledge WHERE scope=? AND source LIKE ?",
                       (scope, "document:" + document_id + ":%"))
            db.execute("DELETE FROM ingested_documents WHERE scope=? AND entry_id=?",
                       (scope, document_id))
            return True
