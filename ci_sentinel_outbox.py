"""Persistent Slack notification dispatcher; never grants repair authority."""
import sqlite3
import time
import uuid
from contextlib import closing

CHANNEL = "C0CLX9G1N13"
MAX_ATTEMPTS = 5

class SlackOutbox:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = str(path), clock
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS ci_slack_outbox (
                repository TEXT NOT NULL, run_id INTEGER NOT NULL, attempt INTEGER NOT NULL,
                head_sha TEXT NOT NULL, conclusion TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending', tries INTEGER NOT NULL DEFAULT 0,
                next_at REAL NOT NULL DEFAULT 0, lease_until REAL NOT NULL DEFAULT 0,
                lease_token TEXT, slack_ts TEXT,
                PRIMARY KEY(repository,run_id,attempt,head_sha))""")

    def claim(self):
        now=self.clock()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""INSERT OR IGNORE INTO ci_slack_outbox
                (repository,run_id,attempt,head_sha,conclusion)
                SELECT repository,run_id,attempt,head_sha,conclusion FROM ci_incidents""")
            # An expired sending lease is ambiguous: Slack may have accepted the message.
            # Do not automatically resend it.
            db.execute("""UPDATE ci_slack_outbox SET state='uncertain'
                WHERE state='sending' AND lease_until<=?""",(now,))
            db.row_factory=sqlite3.Row
            row=db.execute("""SELECT * FROM ci_slack_outbox WHERE state='pending'
                AND next_at<=? AND tries<? ORDER BY next_at,repository,run_id LIMIT 1""",
                (now,MAX_ATTEMPTS)).fetchone()
            if row is None:
                return None
            item=dict(row)
            token=uuid.uuid4().hex
            db.execute("""UPDATE ci_slack_outbox SET state='sending',tries=tries+1,
                lease_token=?,lease_until=? WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?""",
                (token,now+120,*self.key(item)))
            item.update(lease_token=token,tries=item["tries"]+1)
            return item

    @staticmethod
    def key(item):
        return tuple(item[k] for k in ("repository","run_id","attempt","head_sha"))

    def finish(self,item,state,ts=None,delay=0):
        if state not in ("sent","pending","uncertain","dead"):
            raise ValueError("invalid state")
        if state=="pending" and item["tries"]>=MAX_ATTEMPTS:
            state="dead"
        with closing(sqlite3.connect(self.path)) as db, db:
            result=db.execute("""UPDATE ci_slack_outbox SET state=?,slack_ts=?,next_at=?,
                lease_token=NULL,lease_until=0 WHERE repository=? AND run_id=? AND attempt=?
                AND head_sha=? AND state='sending' AND lease_token=?""",
                (state,ts,self.clock()+delay,*self.key(item),item["lease_token"]))
            return result.rowcount==1

    def dispatch_one(self,send):
        """send(channel,text) returns Slack API response or raises.
        Only explicit rate-limit rejection is retried; unknown delivery is quarantined.
        """
        item=self.claim()
        if item is None:
            return "idle"
        repo,run,attempt,sha=self.key(item)
        message=(f"*CODEPHREX | CI Sentinel* — CI failure\n"
                 f"{repo} · run {run} · attempt {attempt} · {sha[:12]}\n"
                 f"Conclusion: {item['conclusion']}\n"
                 f"https://github.com/{repo}/actions/runs/{run}\n"
                 "Diagnostic verification pending; no repair dispatched.")
        try:
            response=send(CHANNEL,message)
        except Exception:
            self.finish(item,"uncertain")
            return "uncertain"
        if response.get("ok") is True and response.get("channel")==CHANNEL and isinstance(response.get("ts"),str) and response["ts"]:
            return "sent" if self.finish(item,"sent",response["ts"]) else "uncertain"
        if response.get("ok") is False and response.get("error")=="ratelimited":
            try:
                delay=max(1,min(3600,int(response.get("retry_after",60))))
            except (TypeError,ValueError):
                delay=60
            self.finish(item,"pending",delay=delay)
            return "dead" if item["tries"]>=MAX_ATTEMPTS else "retry"
        self.finish(item,"uncertain")
        return "uncertain"
