"""Read-only GitHub REST transport for Sentinel diagnostics."""
import requests
from ci_sentinel import REPOSITORIES

class GitHubEvidence:
    def __init__(self, token):
        if not token:
            raise ValueError("read-only GitHub token required")
        self.session=requests.Session()
        self.session.headers.update({"Authorization":"Bearer "+token,
            "Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})

    def _get(self,repo,path,**kwargs):
        if repo not in REPOSITORIES:
            raise ValueError("repository not authorized")
        return self.session.get("https://api.github.com/repos/"+repo+"/"+path,
            timeout=(5,15),allow_redirects=False,**kwargs)

    def _json(self,repo,path):
        with self._get(repo,path) as response:
            response.raise_for_status()
            if response.status_code!=200:
                raise ValueError("unexpected response")
            return response.json()

    def run(self,repo,run_id):
        return self._json(repo,f"actions/runs/{run_id}")

    def pr(self,repo,number):
        return self._json(repo,f"pulls/{number}")

    def main_sha(self,repo):
        return self._json(repo,"git/ref/heads/main")["object"]["sha"]

    def jobs(self,repo,run_id,attempt):
        data=self._json(repo,f"actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
        jobs=data["jobs"]
        if data["total_count"]!=len(jobs):
            raise ValueError("incomplete jobs")
        return jobs

    def log(self,repo,job_id,limit):
        # GitHub returns a short-lived signed URL; never forward the API token.
        from urllib.parse import urlsplit
        with self._get(repo,f"actions/jobs/{job_id}/logs",stream=True) as response:
            if response.status_code!=302:
                raise ValueError("unexpected log redirect")
            url=response.headers["Location"]
        parsed=urlsplit(url)
        if parsed.scheme!="https" or parsed.username or parsed.password or parsed.port not in (None,443):
            raise ValueError("unsafe log redirect")
        host=parsed.hostname or ""
        if not (host.endswith(".blob.core.windows.net") or host.endswith(".actions.githubusercontent.com") or host.endswith(".githubusercontent.com")):
            raise ValueError("unapproved log host")
        # No GitHub authorization header, no redirects or unbounded downloads.
        with requests.get(url,stream=True,timeout=(5,15),allow_redirects=False) as response:
            response.raise_for_status()
            if response.status_code!=200:
                raise ValueError("unexpected log response")
            out=bytearray()
            for chunk in response.iter_content(8192):
                out.extend(chunk)
                if len(out)>limit:
                    raise ValueError("log exceeds diagnostic budget")
        return out.decode("utf-8",errors="replace")
