"""Read-only outbound GitHub polling. No external listener or write token required."""
import json
import os
import re
import sqlite3
import subprocess
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from ci_sentinel import IncidentStore, REPOSITORIES, FAILURES

def utc(value):
    parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("missing timezone")
    return parsed.astimezone(timezone.utc)

class GitHubPoller:
    def __init__(self, path, fetch, clock=lambda:datetime.now(timezone.utc)):
        self.path=str(path)
        self.fetch,self.clock=fetch,clock
        IncidentStore(path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS ci_poll_cursor(repository TEXT PRIMARY KEY, checked_at TEXT NOT NULL)")

    def poll(self,repo):
        if repo not in REPOSITORIES:
            raise ValueError("repository not authorized")
        now=self.clock()
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT checked_at FROM ci_poll_cursor WHERE repository=?",(repo,)).fetchone()
        # On first run, inspect only the preceding ten minutes; overlap later polls.
        since=utc(row[0])-timedelta(minutes=2) if row else now-timedelta(minutes=10)
        runs=self.fetch(repo,since)
        if not isinstance(runs,list) or len(runs)>=100:
            raise ValueError("incomplete poll coverage")
        incidents=[]
        for run in runs:
            if run["repository"]["full_name"]!=repo:
                raise ValueError("repository mismatch")
            updated=utc(run["updated_at"])
            if updated<since or updated>now+timedelta(minutes=2):
                continue
            if run["status"]!="completed" or run["conclusion"] not in FAILURES:
                continue
            ident,attempt,sha=run["id"],run["run_attempt"],run["head_sha"]
            if type(ident) is not int or ident<=0 or type(attempt) is not int or attempt<=0 or not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{40}",sha):
                raise ValueError("invalid run identity")
            if run.get("head_repository",{}).get("full_name")!=repo:
                continue
            incidents.append((repo,ident,attempt,sha,run["conclusion"],now.isoformat()))
        with closing(sqlite3.connect(self.path)) as db,db:
            count=0
            for item in incidents:
                count+=db.execute("""INSERT OR IGNORE INTO ci_incidents
                    (repository,run_id,attempt,head_sha,conclusion,received_at)
                    VALUES(?,?,?,?,?,?)""",item).rowcount
            db.execute("""INSERT INTO ci_poll_cursor(repository,checked_at) VALUES(?,?)
                ON CONFLICT(repository) DO UPDATE SET checked_at=max(checked_at,excluded.checked_at)""",(repo,now.isoformat()))
        return count

class GhReadOnly:
    def __init__(self, executable):
        self.executable=str(executable)
    def __call__(self,repo,since):
        if repo not in REPOSITORIES:
            raise ValueError("repository not authorized")
        # GitHub's list endpoint sorts by creation, not completion. Scan latest 100
        # and fail closed if the oldest visible run is newer than our coverage window.
        result=subprocess.run([self.executable,"api",f"repos/{repo}/actions/runs?per_page=100"],
            capture_output=True,text=True,timeout=30,check=True)
        data=json.loads(result.stdout)
        runs=data["workflow_runs"]
        if data["total_count"]>len(runs):
            if not runs or min(utc(r["created_at"]) for r in runs)>since:
                raise ValueError("poll coverage incomplete")
        return [r for r in runs if utc(r["updated_at"])>=since]

def main():
    import shutil
    gh=shutil.which("gh") or str(Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"GitHub CLI"/"gh.exe")
    poller=GitHubPoller(os.environ["PHREX_CI_DB"],GhReadOnly(gh))
    while True:
        for repo in sorted(REPOSITORIES):
            try:
                count=poller.poll(repo)
                print(repo,"poll OK; new incidents",count,flush=True)
            except Exception as exc:
                print(repo,"poll unavailable",type(exc).__name__,flush=True)
        time.sleep(60)

if __name__=="__main__":
    main()
