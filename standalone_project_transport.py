"""Explicit read-only GitHub transport for standalone sessions.

No production credential loading, proxy inheritance, redirects, retries,
mutating HTTP methods or arbitrary endpoints. Transport timeouts are not
a guaranteed total execution deadline.
"""
import re
import requests
from types import MappingProxyType

ENDPOINTS=MappingProxyType({
    "pulls?state=open&per_page=1":list,
    "pulls?state=open&per_page=10":list,
    "actions/runs?status=completed&per_page=10":dict,
    "actions/runs?per_page=1":dict,
    "dependabot/alerts?state=open&per_page=10":list,
    "commits?per_page=1":list,
})
MAX_BYTES=2*1024*1024

def make_fetch(repositories):
    if type(repositories) is not dict or not 1<=len(repositories)<=6:
        raise ValueError("Expected explicit bounded repository inventory")
    allowed=frozenset(repositories.values())
    if any(type(r) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",r)
           or any(p in (".","..") for p in r.split("/")) for r in allowed):
        raise ValueError("Invalid repository")
    def fetch(repo,endpoint,token):
        if repo not in allowed or endpoint not in ENDPOINTS:
            raise ValueError("Read operation not allowed")
        if type(token) is not str or not re.fullmatch(r"[A-Za-z0-9_]{20,512}",token):
            raise ValueError("Invalid independent credential format")
        with requests.Session() as session:
            session.trust_env=False
            with session.get("https://api.github.com/repos/"+repo+"/"+endpoint,
                headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json",
                         "X-GitHub-Api-Version":"2022-11-28"},
                timeout=(2,3),allow_redirects=False,stream=True) as response:
                if response.status_code in (401,403):
                    # A 403 may also be a rate limit, not an invalid credential.
                    if response.status_code==401 or (response.headers.get("X-RateLimit-Remaining")!="0" and not response.headers.get("Retry-After")):
                        raise PermissionError("GitHub read denied")
                if response.status_code!=200:
                    raise requests.HTTPError("GitHub read unavailable")
                data=bytearray()
                for chunk in response.iter_content(chunk_size=16384):
                    data.extend(chunk)
                    if len(data)>MAX_BYTES:
                        raise ValueError("GitHub response exceeds budget")
        import json
        result=json.loads(data)
        if type(result) is not ENDPOINTS[endpoint]:
            raise ValueError("Invalid GitHub result shape")
        if type(result) is dict and type(result.get("workflow_runs")) is not list:
            raise ValueError("Invalid workflow response")
        return result
    return fetch
