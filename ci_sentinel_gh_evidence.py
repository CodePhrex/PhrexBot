"""Read-only GitHub CLI evidence transport; no credential extraction."""
import json
import subprocess
import threading
from ci_sentinel import REPOSITORIES
from ci_sentinel_diagnostics import MAX_LOG_BYTES, SHA

class GhEvidence:
    def __init__(self, executable):
        self.executable = str(executable)
        self.identities = {}

    def _read(self, args, limit):
        with subprocess.Popen([self.executable, *args], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as p:
            timer = threading.Timer(40, lambda: p.kill() if p.poll() is None else None)
            timer.start()
            try:
                data = p.stdout.read(limit + 1)
                if len(data) > limit:
                    p.kill()
                    raise ValueError("response budget exceeded")
                if p.wait(timeout=5) or not data.strip():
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
