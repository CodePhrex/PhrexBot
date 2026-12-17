"""Read-only GitHub CLI evidence transport; no credential extraction."""
import json
import subprocess
import threading
import time
from urllib.parse import urlencode
from ci_sentinel import REPOSITORIES
from ci_sentinel_diagnostics import MAX_LOG_BYTES, SHA

class GhEvidence:
    def __init__(self, executable, request_budget=None, deadline_seconds=None):
        if request_budget is not None and (type(request_budget) is not int or not 1<=request_budget<=200):
            raise ValueError("invalid request budget")
        if deadline_seconds is not None and (type(deadline_seconds) not in (int,float) or not 0<deadline_seconds<=600):
            raise ValueError("invalid deadline")
        self.executable = str(executable)
        self.identities = {}
        self.request_budget=request_budget
        self.requests_used=0
        self.deadline=None if deadline_seconds is None else time.monotonic()+deadline_seconds
        self.halted=False

    def exhausted(self):
        return (self.halted or
                (self.request_budget is not None and self.requests_used>=self.request_budget) or
                (self.deadline is not None and time.monotonic()>=self.deadline))

    def _read(self, args, limit):
        if self.exhausted():
            raise ValueError("evidence budget exhausted")
        self.requests_used+=1
        timeout=40 if self.deadline is None else min(40,max(0.001,self.deadline-time.monotonic()))
        with subprocess.Popen([self.executable, *args], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
            timer = threading.Timer(timeout, lambda: p.kill() if p.poll() is None else None)
            timer.start()
            try:
                data = p.stdout.read(limit + 1)
                if len(data) > limit:
                    p.kill()
                    raise ValueError("response budget exceeded")
                if p.wait(timeout=5) or not data.strip():
                    # Budgeted discovery stops on transport failure, including throttling.
                    if self.request_budget is not None or self.deadline is not None:
                        self.halted=True
                    raise ValueError("response unavailable")
                return data
            finally:
                timer.cancel()
                if p.poll() is None:
                    p.kill()

    def _get(self, repo, path):
        if repo not in REPOSITORIES:
            raise ValueError("repository scope")
        return json.loads(self._read(["api", "repos/" + repo + "/" + path], 2*1024*1024))

    def run(self, repo, run_id):
        return self._get(repo, f"actions/runs/{run_id}")

    def successful_runs(self, repo, workflow_id, branch, event, head_sha):
        if type(workflow_id) is not int or workflow_id<=0:
            raise ValueError("workflow identity")
        if not isinstance(branch,str) or not branch or len(branch)>255 or event not in ("push","pull_request"):
            raise ValueError("workflow scope")
        if not isinstance(head_sha,str) or not SHA.fullmatch(head_sha):
            raise ValueError("commit identity")
        query=urlencode(dict(branch=branch,event=event,status="success",head_sha=head_sha,per_page=20))
        data=self._get(repo,f"actions/workflows/{workflow_id}/runs?{query}")
        rows=data["workflow_runs"]
        if not isinstance(rows,list) or len(rows)>20 or data["total_count"]!=len(rows):
            raise ValueError("incomplete candidate evidence")
        return rows

    def commit_prs(self, repo, sha):
        if not isinstance(sha,str) or not SHA.fullmatch(sha):
            raise ValueError("commit identity")
        rows=self._get(repo,f"commits/{sha}/pulls?per_page=20")
        # The transport does not expose pagination headers; reject a full page.
        if not isinstance(rows,list) or len(rows)>=20:
            raise ValueError("incomplete PR associations")
        return rows

    def pr(self, repo, number):
        return self._get(repo, f"pulls/{number}")

    def main_sha(self, repo):
        return self._get(repo, "git/ref/heads/main")["object"]["sha"]

    def is_ancestor(self, repo, base, head):
        if not all(isinstance(s,str) and SHA.fullmatch(s) for s in (base,head)):
            return False
        data=self._get(repo,f"compare/{base}...{head}?per_page=1")
        return (data["base_commit"]["sha"]==base and
                data["merge_base_commit"]["sha"]==base and
                data["status"] in ("ahead","identical"))

    def jobs(self, repo, run_id, attempt):
        self.identities.clear()
        data = self._get(repo, f"actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
        jobs = data["jobs"]
        if data["total_count"] != len(jobs):
            raise ValueError("incomplete jobs")
        for j in jobs:
            if j["run_id"] != run_id or j["run_attempt"] != attempt:
                raise ValueError("job identity mismatch")
            if type(j["id"]) is not int or j["id"] <= 0:
                raise ValueError("invalid job ID")
        self.identities = {(repo,j["id"]):(run_id,attempt) for j in jobs}
        return jobs

    def log(self, repo, job_id, limit):
        if repo not in REPOSITORIES or (repo,job_id) not in self.identities:
            raise ValueError("unverified job")
        run_id, attempt = self.identities[(repo,job_id)]
        # A job-specific log is requested only after verified attempt-scoped discovery.
        before = self._get(repo, f"actions/jobs/{job_id}")
        if before["id"] != job_id or before["run_id"] != run_id or before["run_attempt"] != attempt:
            raise ValueError("job changed")
        data = self._read(["run","view",str(run_id),"--repo",repo,"--job",str(job_id),"--log-failed"], min(limit,MAX_LOG_BYTES))
        after = self._get(repo, f"actions/jobs/{job_id}")
        if after["id"] != job_id or after["run_id"] != run_id or after["run_attempt"] != attempt:
            raise ValueError("job changed")
        return data.decode("utf-8", "replace")
