"""Bounded read-only GitHub requests; never log credentials or response bodies."""
import logging
import time
import requests

LOG = logging.getLogger("phrex.audit")


def fetch(repo, endpoint, token):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    for attempt in range(2):
        start = time.monotonic()
        try:
            response = requests.get(f"https://api.github.com/repos/{repo}/{endpoint}", headers=headers, timeout=15, allow_redirects=False)
        except (requests.Timeout, requests.ConnectionError) as exc:
            LOG.warning("GitHub transport failure: %s", type(exc).__name__)
            if attempt == 0 and not isinstance(exc, requests.exceptions.SSLError):
                time.sleep(0.5)
                continue
            raise
        code = response.status_code
        LOG.info("GitHub HTTP %d latency_ms=%d", code, int((time.monotonic()-start)*1000))
        if code in (429, 403) or response.headers.get("Retry-After") or response.headers.get("X-RateLimit-Remaining") == "0":
            response.raise_for_status()
        elif code in (500, 502, 503, 504) and attempt == 0:
            time.sleep(0.5)
            continue
        response.raise_for_status()
        if not 200 <= code < 300:
            raise requests.HTTPError("Unexpected GitHub status")
        return response.json()
