"""Durable, deduplicated lifecycle notifications; trusted producers only."""
import sqlite3
import time
import uuid
from contextlib import closing
from ci_sentinel_lifecycle import message, detailed_message
from ci_sentinel_outbox import CHANNEL, MAX_ATTEMPTS

class LifecycleOutbox:
    def __init__(self,path,clock=time.time):
        self.path,self.clock=str(path),clock
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS ci_lifecycle_outbox (
                repository TEXT NOT NULL, run_id INTEGER NOT NULL,
                attempt INTEGER NOT NULL, head_sha TEXT NOT NULL,
                event TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
                tries INTEGER NOT NULL DEFAULT 0, next_at REAL NOT NULL DEFAULT 0,
                lease_until REAL NOT NULL DEFAULT 0, token TEXT, slack_ts TEXT,
                PRIMARY KEY(repository,run_id,attempt,head_sha,event))""")

    def enqueue(self,repository,run_id,attempt,head_sha,event):
        if message(repository,run_id,attempt,head_sha,event) is None:
            return False
        key=(repository,run_id,attempt,head_sha)
        with closing(sqlite3.connect(self.path)) as db,db:
            cur=db.execute("""INSERT OR IGNORE INTO ci_lifecycle_outbox
                (repository,run_id,attempt,head_sha,event)
                SELECT repository,run_id,attempt,head_sha,? FROM ci_incidents
                WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?""",
                (event,*key))
            return cur.rowcount==1

    @staticmethod
    def key(item):
        return tuple(item[k] for k in ("repository","run_id","attempt","head_sha","event"))

    def claim(self):
        now=self.clock()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""UPDATE ci_lifecycle_outbox SET state='uncertain',token=NULL
                WHERE state='sending' AND lease_until<=?""",(now,))
            db.row_factory=sqlite3.Row
            row=db.execute("""SELECT * FROM ci_lifecycle_outbox WHERE state='pending'
                AND next_at<=? AND tries<? ORDER BY next_at,rowid LIMIT 1""",
                (now,MAX_ATTEMPTS)).fetchone()
            if row is None:
                return None
            item=dict(row)
            token=uuid.uuid4().hex
            db.execute("""UPDATE ci_lifecycle_outbox SET state='sending',tries=tries+1,
                token=?,lease_until=? WHERE repository=? AND run_id=? AND attempt=?
                AND head_sha=? AND event=?""",(token,now+120,*self.key(item)))
            item.update(token=token,tries=item["tries"]+1)
            return item

    def finish(self,item,state,ts=None,delay=0):
        if state not in ("sent","pending","uncertain","dead"):
            raise ValueError("invalid delivery state")
        if state=="pending" and item["tries"]>=MAX_ATTEMPTS:
            state="dead"
        with closing(sqlite3.connect(self.path)) as db,db:
            cur=db.execute("""UPDATE ci_lifecycle_outbox SET state=?,slack_ts=?,
                next_at=?,token=NULL,lease_until=0 WHERE repository=? AND run_id=?
                AND attempt=? AND head_sha=? AND event=? AND state='sending' AND token=?""",
                (state,ts,self.clock()+delay,*self.key(item),item["token"]))
            return state if cur.rowcount==1 else "uncertain"

    def render(self,item):
        """Read decision metadata only for the same recorded blocked incident."""
        reason=classification=None
        if item["event"]=="blocked":
            try:
                with closing(sqlite3.connect(self.path)) as db:
                    columns={row[1] for row in db.execute("PRAGMA table_info(ci_repair)")}
                    if {"decision_reason","failure_classification"}.issubset(columns):
                        row=db.execute("""SELECT decision_reason,failure_classification
                            FROM ci_repair WHERE repository=? AND run_id=? AND attempt=?
                            AND head_sha=? AND state='blocked'""",self.key(item)[:4]).fetchone()
                        if row is not None:
                            reason,classification=row
            except sqlite3.Error:
                pass
        return detailed_message(*self.key(item),reason=reason,classification=classification)

    def dispatch_one(self,send):
        item=self.claim()
        if item is None:
            return "idle"
        body=self.render(item)
        if body is None:
            return self.finish(item,"dead")
        try:
            result=send(CHANNEL,body)
        except Exception:
            return self.finish(item,"uncertain")
        if isinstance(result,dict):
            ts=result.get("ts")
            if result.get("ok") is True and result.get("channel")==CHANNEL and isinstance(ts,str) and ts:
                return self.finish(item,"sent",ts)
            if result.get("ok") is False and result.get("error")=="ratelimited":
                try:
                    delay=max(1,min(3600,int(result.get("retry_after",60))))
                except (ValueError,TypeError,OverflowError):
                    delay=60
                state=self.finish(item,"pending",delay=delay)
                return "retry" if state=="pending" else state
        return self.finish(item,"uncertain")
