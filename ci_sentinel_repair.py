"""Durable, fail-closed repair dispatch contract. No shell or write credentials."""
import json
import sqlite3
import time
import uuid
from contextlib import closing
from ci_sentinel import REPOSITORIES
from ci_sentinel_diagnostics import diagnose, SHA

# Only fixed diagnostic codes may be persisted; never raw CI logs.
REASONS=frozenset(("invalid_incident","run_identity_mismatch","attempt_changed",
    "no_current_failure","foreign_head","ambiguous_pr","invalid_pr","pr_scope_mismatch",
    "pr_head_changed","main_head_changed","unsupported_event","incomplete_jobs",
    "job_identity_mismatch","invalid_job","no_failed_job_evidence","evidence_unavailable",
    "authorization_denied","authorization_error","diagnostic_unverified"))
CLASSIFICATIONS=frozenset(("test_failure","compile_failure","dependency_failure","infrastructure","mixed","unknown"))

def decision_reason(result):
    reason=result.get("reason")
    return reason if isinstance(reason,str) and reason in REASONS else "diagnostic_unverified"

def decision_classification(result):
    jobs=result.get("failed_jobs",[])
    labels={j.get("classification") for j in jobs}
    if not labels or not labels.issubset(CLASSIFICATIONS):
        return None
    return next(iter(labels)) if len(labels)==1 else "mixed"

MAX_ATTEMPTS=3
LEASE_SECONDS=300

class RepairQueue:
    def __init__(self,path,clock=time.time):
        self.path,self.clock=str(path),clock
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS ci_repair (
              repository TEXT NOT NULL,run_id INTEGER NOT NULL,attempt INTEGER NOT NULL,
              head_sha TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'pending',
              tries INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0,
              lease_until REAL NOT NULL DEFAULT 0,token TEXT,receipt TEXT,
              PRIMARY KEY(repository,run_id,attempt,head_sha))""")
            db.execute("BEGIN IMMEDIATE")
            columns={row[1] for row in db.execute("PRAGMA table_info(ci_repair)")}
            for column in ("decision_reason","failure_classification"):
                if column not in columns:
                    db.execute(f"ALTER TABLE ci_repair ADD COLUMN {column} TEXT")

    @staticmethod
    def key(item):
        return tuple(item[k] for k in ("repository","run_id","attempt","head_sha"))

    def claim(self,allowed):
        now=self.clock()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""INSERT OR IGNORE INTO ci_repair(repository,run_id,attempt,head_sha)
                          SELECT repository,run_id,attempt,head_sha FROM ci_incidents""")
            db.execute("UPDATE ci_repair SET state='uncertain' WHERE state='leased' AND lease_until<=?",(now,))
            db.row_factory=sqlite3.Row
            for row in db.execute("""SELECT * FROM ci_repair WHERE state='pending' AND next_at<=?
                    AND tries<? ORDER BY next_at,repository,run_id""",(now,MAX_ATTEMPTS)):
                if row["repository"] not in allowed:
                    continue
                # Only one outstanding repair per repository, including uncertain deliveries.
                if db.execute("""SELECT 1 FROM ci_repair WHERE repository=? AND state IN
                         ('leased','dispatched','uncertain') LIMIT 1""",(row["repository"],)).fetchone():
                    continue
                item=dict(row)
                token=uuid.uuid4().hex
                db.execute("""UPDATE ci_repair SET state='leased',tries=tries+1,token=?,lease_until=?
                         WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?""",
                         (token,now+LEASE_SECONDS,*self.key(item)))
                item.update(token=token,tries=item["tries"]+1)
                return item
        return None

    def finish(self,item,state,receipt=None,delay=0,*,reason=None,classification=None):
        if state not in ("pending","blocked","stale","dispatched","uncertain","dead"):
            raise ValueError("invalid transition")
        if state=="pending" and item["tries"]>=MAX_ATTEMPTS:
            state="dead"
        with closing(sqlite3.connect(self.path)) as db,db:
            cur=db.execute("""UPDATE ci_repair SET state=?,receipt=?,next_at=?,token=NULL,lease_until=0,decision_reason=?,failure_classification=?
                 WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?
                 AND state='leased' AND token=? AND lease_until>?""",
                 (state,receipt,self.clock()+delay,reason if reason in REASONS else None,
                  classification if classification in CLASSIFICATIONS else None,*self.key(item),item["token"],self.clock()))
            return state if cur.rowcount==1 else "uncertain"

    def dispatch_one(self,api,authorize,dispatch,allowed=frozenset()):
        """Trusted local callbacks only. An empty allowlist disables dispatch.
        dispatch accepts structured evidence and an idempotency key, not commands.
        Only an explicit no-side-effect rejection can be retried.
        """
        scope=REPOSITORIES.intersection(allowed)
        if not scope:
            return "disabled"
        item=self.claim(scope)
        if item is None:
            return "idle"
        result=diagnose(item,api,scope)
        if result["state"]=="stale":
            return self.finish(item,"stale",reason=decision_reason(result))
        if result["state"]!="diagnosed":
            return self.finish(item,"blocked",reason=decision_reason(result))
        try:
            if authorize(result) is not True:
                return self.finish(item,"blocked",reason="authorization_denied",classification=decision_classification(result))
        except Exception:
            return self.finish(item,"blocked",reason="authorization_error",classification=decision_classification(result))
        # Reverify after authorization, before invoking the privileged adapter.
        result=diagnose(item,api,scope)
        if result["state"]!="diagnosed":
            return self.finish(item,"stale" if result["state"]=="stale" else "blocked",reason=decision_reason(result))
        # Authorization or diagnostics may have consumed the lease. Never dispatch expired work.
        with closing(sqlite3.connect(self.path)) as db:
            active=db.execute("""SELECT 1 FROM ci_repair WHERE repository=? AND run_id=? AND attempt=?
                AND head_sha=? AND state='leased' AND token=? AND lease_until>?""",
                (*self.key(item),item["token"],self.clock())).fetchone()
        if not active:
            return "uncertain"
        key=":".join(map(str,self.key(item)))
        try:
            response=dispatch(result,key)
            if isinstance(response,dict) and response.get("status")=="accepted":
                receipt=response.get("receipt")
                if isinstance(receipt,str) and 0<len(receipt)<=128 and receipt.isascii() and receipt.isprintable():
                    return self.finish(item,"dispatched",receipt)
            if isinstance(response,dict) and response.get("status")=="not_started" and response.get("retryable") is True:
                return self.finish(item,"pending",delay=min(300,30*2**(item["tries"]-1)))
        except Exception:
            pass
        return self.finish(item,"uncertain")

    def verify_recovery(self,item,api,run_id,expected_sha,workflow_id,required_jobs,pr_number=None):
        """Verify a separately supplied replacement run; never merge or infer success."""
        if not required_jobs or type(run_id) is not int or run_id<=0 or not isinstance(expected_sha,str) or not SHA.fullmatch(expected_sha):
            return False
        repo=item["repository"]
        if repo not in REPOSITORIES:
            return False
        try:
            original=api.run(repo,item["run_id"])
            run=api.run(repo,run_id)
            if original["workflow_id"]!=workflow_id or run["workflow_id"]!=workflow_id:
                return False
            if run["id"]!=run_id or run["repository"]["full_name"]!=repo or run["head_sha"]!=expected_sha or run["status"]!="completed" or run["conclusion"]!="success":
                return False
            if run.get("head_repository",{}).get("full_name")!=repo:
                return False
            if run_id==item["run_id"] and run["run_attempt"]<=item["attempt"]:
                return False
            if original["event"]=="pull_request":
                if type(pr_number) is not int or pr_number<=0 or [p["number"] for p in original["pull_requests"]]!=[pr_number] or [p["number"] for p in run["pull_requests"]]!=[pr_number] or run["event"]!="pull_request":
                    return False
                pr=api.pr(repo,pr_number)
                if pr["state"]!="open" or pr.get("draft") is not False or pr["head"]["sha"]!=expected_sha or pr["head"]["repo"]["full_name"]!=repo or pr["base"]["repo"]["full_name"]!=repo or pr["base"]["ref"]!="main":
                    return False
            elif original["event"]=="push" and original["head_branch"]=="main":
                if run["event"]!="push" or run["head_branch"]!="main" or api.main_sha(repo)!=expected_sha:
                    return False
            else:
                return False
            jobs=api.jobs(repo,run_id,run["run_attempt"])
            if not jobs or not all(j["run_id"]==run_id and j["run_attempt"]==run["run_attempt"] and j["status"]=="completed" and j["conclusion"]=="success" for j in jobs):
                return False
            if not set(required_jobs).issubset({j["name"] for j in jobs}):
                return False
            with closing(sqlite3.connect(self.path)) as db,db:
                cur=db.execute("""UPDATE ci_repair SET state='recovered',receipt=?
                    WHERE repository=? AND run_id=? AND attempt=? AND head_sha=? AND state='dispatched'""",
                    (json.dumps({"run_id":run_id,"head_sha":expected_sha,"attempt":run["run_attempt"]}),*self.key(item)))
                return cur.rowcount==1
        except Exception:
            return False
