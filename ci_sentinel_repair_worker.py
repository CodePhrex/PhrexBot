"""Single-cycle repair worker. No automatic push or merge."""
from pathlib import Path
from ci_sentinel import REPOSITORIES
from ci_sentinel_repair import RepairQueue
from ci_sentinel_codex import prepare

def cycle(path, api, clones, root, codex, git, approved, *, enabled=False, sandbox_accepted=False):
    """Approved scope and sandbox acceptance must come from trusted local configuration."""
    if enabled is not True or sandbox_accepted is not True:
        return "disabled"
    scope=REPOSITORIES.intersection(approved).intersection(clones)
    if not scope:
        return "disabled"
    queue=RepairQueue(path)
    def authorize(evidence):
        return evidence["repository"] in scope and all(
            j["classification"] in ("test_failure","compile_failure","dependency_failure")
            for j in evidence["failed_jobs"])
    def dispatch(evidence,key):
        return prepare(evidence,key,Path(root),clones,codex,git)
    return queue.dispatch_one(api,authorize,dispatch,scope)
