"""Explicit opt-in, bounded local transcript storage. No provider access."""
import sqlite3
import json
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
from contextlib import closing
import re
import os

MAX_SESSIONS=100
MAX_BYTES=4_000_000
ROLES=frozenset(("YOU","PHREX","SYSTEM","SUCCESS","WARNING","ERROR","TELEMETRY"))

def default_path():
    return Path(os.environ["LOCALAPPDATA"])/"CodePhrex"/"PhrexStandalone"/"data"/"conversations.sqlite3"

def valid_id(value):
    return isinstance(value,str) and re.fullmatch("[a-f0-9]{32}",value) is not None

def validated(rows):
    if not isinstance(rows,list) or len(rows)>100:
        raise ValueError("Invalid transcript")
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"role","text","wall"}:
            raise ValueError("Invalid message")
        if row["role"] not in ROLES or not isinstance(row["text"],str) or len(row["text"])>16000:
            raise ValueError("Invalid message")
        stamp=datetime.fromisoformat(row["wall"])
        if stamp.utcoffset() is None:
            raise ValueError("Invalid message timestamp")
    return rows

class ConversationStore:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, title TEXT NOT NULL, updated TEXT NOT NULL, messages TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0)")

    def connect(self):
        db=sqlite3.connect(self.path,timeout=3)
        db.execute("PRAGMA secure_delete=ON")
        return db

    def create(self,title="New conversation"):
        if not isinstance(title,str) or not 1<=len(title)<=80:
            raise ValueError("Invalid title")
        key=uuid4().hex
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM sessions").fetchone()[0]>=MAX_SESSIONS:
                raise ValueError("Session capacity reached; delete a conversation first")
            db.execute("INSERT INTO sessions VALUES (?,?,?,?,0)",(key,title,datetime.now(timezone.utc).isoformat(),"[]"))
        return key

    def list(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT id,title,updated FROM sessions ORDER BY updated DESC,id LIMIT ?",(MAX_SESSIONS,)).fetchall()

    def load(self,key):
        if not valid_id(key): raise ValueError("Invalid session ID")
        with closing(self.connect()) as db:
            row=db.execute("SELECT messages,revision FROM sessions WHERE id=?",(key,)).fetchone()
        if row is None: raise ValueError("Conversation not found")
        if len(row[0].encode("utf-8"))>MAX_BYTES: raise ValueError("Transcript too large")
        return validated(json.loads(row[0])),row[1]

    def save(self,key,rows,revision):
        if not valid_id(key): raise ValueError("Invalid session ID")
        raw=json.dumps(validated(rows),ensure_ascii=True)
        if len(raw.encode("utf-8"))>MAX_BYTES: raise ValueError("Transcript too large")
        with closing(self.connect()) as db,db:
            changed=db.execute("UPDATE sessions SET messages=?,updated=?,revision=revision+1 WHERE id=? AND revision=?",(raw,datetime.now(timezone.utc).isoformat(),key,revision)).rowcount
            if changed!=1: raise ValueError("Conversation changed or deleted; reopen before saving")
        return revision+1

    def rename(self,key,title):
        if not valid_id(key) or not isinstance(title,str) or not 1<=len(title)<=80:
            raise ValueError("Invalid session or title")
        with closing(self.connect()) as db,db:
            if db.execute("UPDATE sessions SET title=? WHERE id=?",(title,key)).rowcount!=1: raise ValueError("Conversation not found")

    def delete(self,key):
        if not valid_id(key): raise ValueError("Invalid session ID")
        with closing(self.connect()) as db,db:
            if db.execute("DELETE FROM sessions WHERE id=?",(key,)).rowcount!=1: raise ValueError("Conversation not found")
