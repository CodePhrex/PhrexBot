"""Read-only local incident dashboard. Never expose raw logs, receipts or credentials."""
import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from ci_sentinel import REPOSITORIES
from ci_sentinel_diagnostics import SHA
from ci_sentinel_lifecycle import REASON_LABELS, CLASSIFICATION_LABELS

def snapshot(path):
    # Read-only URI prevents accidental database creation or mutation.
    uri=Path(path).resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True,timeout=3)) as db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN")
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "ci_incidents" not in tables:
            raise ValueError("incident schema unavailable")
        joins=""
        fields=""
        for table,alias in [("ci_slack_outbox","s"),("ci_repair","r")]:
            if table in tables:
                joins+=f" LEFT JOIN {table} {alias} USING(repository,run_id,attempt,head_sha)"
                fields+=f", {alias}.state AS {alias}_state, {alias}.tries AS {alias}_tries"
            else:
                fields+=f", NULL AS {alias}_state, NULL AS {alias}_tries"
        columns={row[1] for row in db.execute("PRAGMA table_info(ci_repair)")} if "ci_repair" in tables else set()
        for column in ("decision_reason","failure_classification"):
            if column in columns:
                fields+=f", CASE WHEN r.state IN ('blocked','stale') THEN r.{column} END AS {column}"
            else:
                fields+=f", NULL AS {column}"
        if "ci_historical_evidence" in tables:
            joins+=" LEFT JOIN ci_historical_evidence h USING(repository,run_id,attempt,head_sha)"
            fields+=", h.observation AS historical_observation, h.observed_attempt AS historical_attempt"
        else:
            fields+=", NULL AS historical_observation, NULL AS historical_attempt"
        if "ci_candidate_validation" in tables:
            joins+=" LEFT JOIN ci_candidate_validation v USING(repository,run_id,attempt,head_sha)"
            fields+=", CASE WHEN v.disposition IN ('review_required','quarantined') THEN v.disposition END AS review_state"
            fields+=", CASE WHEN v.disposition='review_required' AND v.regression_status='passed' THEN 'passed' WHEN v.repository IS NOT NULL THEN 'unverified' END AS regression_state"
        else:
            fields+=", NULL AS review_state, NULL AS regression_state"
        sql=("SELECT i.repository,i.run_id,i.attempt,i.head_sha,i.conclusion,i.received_at"+fields+
             " FROM ci_incidents i"+joins+" ORDER BY i.received_at DESC LIMIT 201")
        rows=[dict(r) for r in db.execute(sql)]
        for row in rows:
            observation=row["historical_observation"]
            attempt=row["historical_attempt"]
            valid=(type(attempt) is int and (
                (observation=="failure_observed" and attempt==row["attempt"]) or
                (observation in ("newer_attempt_succeeded","superseded_attempt") and attempt>row["attempt"])))
            if not valid:
                row["historical_observation"]="unverified" if observation is not None else None
                row["historical_attempt"]=None
            row["replacement_evidence"]=None
            if "ci_replacement_evidence" in tables:
                replacement=db.execute("""SELECT replacement_run_id,replacement_attempt,replacement_head_sha,
                    workflow_id,pr_number FROM ci_replacement_evidence
                    WHERE repository=? AND run_id=? AND attempt=? AND head_sha=?
                    ORDER BY checked_at DESC,replacement_run_id DESC,replacement_attempt DESC,
                    replacement_head_sha DESC LIMIT 1""",
                    tuple(row[k] for k in ("repository","run_id","attempt","head_sha"))).fetchone()
                if replacement is not None:
                    evidence=dict(replacement)
                    if (all(type(evidence[k]) is int and evidence[k]>0 for k in
                            ("replacement_run_id","replacement_attempt","workflow_id"))
                        and type(evidence["pr_number"]) is int and evidence["pr_number"]>=0
                        and evidence["replacement_run_id"]!=row["run_id"]
                        and isinstance(evidence["replacement_head_sha"],str)
                        and SHA.fullmatch(evidence["replacement_head_sha"])):
                        row["replacement_evidence"]=evidence
            row["decision_reason"]=REASON_LABELS.get(row["decision_reason"])
            row["failure_classification"]=CLASSIFICATION_LABELS.get(row["failure_classification"])
        return {"incidents":[r for r in rows[:200] if r["repository"] in REPOSITORIES],
                "truncated":len(rows)>200,"repair_adapter":"not_verified","read_only":True}

def make_handler(path,port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def setup(self):
            super().setup()
            self.connection.settimeout(5)
        def reply(self,code,body,kind):
            self.send_response(code)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            if self.headers.get("Host") not in (f"127.0.0.1:{port}",f"localhost:{port}"):
                return self.reply(403,b"Forbidden","text/plain")
            if self.headers.get("Sec-Fetch-Site") not in (None,"none","same-origin"):
                return self.reply(403,b"Forbidden","text/plain")
            route=urlsplit(self.path).path
            if route=="/api/incidents":
                try:
                    data=json.dumps(snapshot(path)).encode()
                except (sqlite3.Error,ValueError,OSError):
                    return self.reply(503,b'{"error":"incident data unavailable"}',"application/json")
                return self.reply(200,data,"application/json")
            assets={"/":("sentinel.html","text/html; charset=utf-8"),"/sentinel.js":("sentinel.js","application/javascript"),"/sentinel.css":("sentinel.css","text/css")}
            if route not in assets:
                return self.reply(404,b"Not found","text/plain")
            name,kind=assets[route]
            return self.reply(200,(Path(__file__).parent/"sentinel_ui"/name).read_bytes(),kind)
    return Handler

def main():
    port=int(os.environ.get("PHREX_CI_DASHBOARD_PORT","8788"))
    path=os.environ.get("PHREX_CI_DB","ci-incidents.sqlite3")
    with HTTPServer(("127.0.0.1",port),make_handler(path,port)) as server:
        print(f"CI Sentinel dashboard: http://127.0.0.1:{port}",flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
