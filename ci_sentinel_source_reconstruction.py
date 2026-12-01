"""Source reconstruction interface. No built-in Git backend or execution."""
import hashlib
import re
from ci_sentinel import REPOSITORIES
from ci_sentinel_artifact_binding import bind_pair, verify_pair

def reconstruct(repository, head_sha, expected_digest, patch, backend=None):
    """Require independent controller-owned backend, never candidate worktree bytes.

    Backend contract: read_baseline(repo, exact_sha) returns (resolved_sha, archive);
    apply_patch(repo, exact_sha, patch) returns (resolved_sha, applied_digest, archive).
    Backend must independently reconstruct from trusted Git objects and use a
    disposable index. This interface alone does not prove backend independence.
    """
    if repository not in REPOSITORIES or backend is None:
        return None
    if not isinstance(head_sha,str) or not re.fullmatch("[a-f0-9]{40}",head_sha):
        return None
    if type(patch) is not bytes or not 0<len(patch)<=1024*1024:
        return None
    if hashlib.sha256(patch).hexdigest()!=expected_digest:
        return None
    try:
        resolved, baseline=backend.read_baseline(repository,head_sha)
        if resolved!=head_sha:
            return None
        resolved, applied, candidate=backend.apply_patch(repository,head_sha,patch)
        if resolved!=head_sha or applied!=expected_digest:
            return None
        pair=bind_pair(repository,head_sha,expected_digest,patch,baseline,candidate)
        return pair if verify_pair(pair) else None
    except Exception:
        return None
