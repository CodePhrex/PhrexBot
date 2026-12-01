"""Independent read-only candidate inspection; never execute candidate code."""
import hashlib
import re
import subprocess
import threading
from pathlib import Path
from ci_sentinel import REPOSITORIES

SHA = re.compile(r"^[a-f0-9]{40}$")
MAX_PATCH = 1024 * 1024

def bounded_read(args, *, cwd, limit=MAX_PATCH, timeout=15):
    """Bound pipe collection and kill the direct child on timeout or overflow."""
    with subprocess.Popen(args, cwd=cwd, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        def expire():
            try:
                proc.kill()
            except OSError:
                pass
        timer = threading.Timer(timeout, expire)
        timer.daemon = True
        timer.start()
        try:
            output = proc.stdout.read(limit + 1)
            if len(output) > limit:
                raise ValueError("output limit exceeded")
            if proc.wait(timeout=2) != 0:
                raise ValueError("git inspection failed")
            return output
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()

def inspect_candidate(item, root, git, read_command=bounded_read):
    """Return a patch fingerprint for manual review, never a test-success assertion."""
    try:
        repo, sha = item["repository"], item["head_sha"]
        if repo not in REPOSITORIES or not SHA.fullmatch(sha):
            return None
        if item.get("state") != "dispatched":
            return None
        key = ":".join(map(str, (repo, item["run_id"], item["attempt"], sha)))
        ident = hashlib.sha256(key.encode()).hexdigest()[:24]
        if item.get("receipt") != "sentinel/repair-" + ident:
            return None
        root = Path(root).resolve()
        work = root / ident
        if work.is_symlink() or work.resolve().parent != root or not work.is_dir():
            return None
        if not Path(git).is_absolute() or Path(git).suffix.lower() != ".exe":
            return None
        def read(*args):
            return read_command([git, "-c", "core.hooksPath=NUL", *args],
                                cwd=str(work), limit=MAX_PATCH, timeout=15)
        if read("rev-parse", "HEAD").strip() != sha.encode():
            return None
        if read("symbolic-ref", "--short", "HEAD").strip() != item["receipt"].encode():
            return None
        if read("diff", "--cached", "--name-only", "-z") or read("ls-files", "--others", "--exclude-standard", "-z"):
            return None
        names = read("diff", "--no-renames", "--name-only", "-z").split(b"\0")
        paths = [n.decode("utf-8", errors="strict").casefold() for n in names if n]
        if not paths or any(p.startswith((".github/", "tests/")) or
                           p.endswith(("agents.md", ".gitmodules", ".gitattributes")) or
                           p.startswith("test_") or "/test_" in p for p in paths):
            return None
        patch = read("diff", "--binary", "--no-ext-diff", "--no-textconv", "--no-renames", "HEAD", "--")
        if not patch or len(patch) > MAX_PATCH:
            return None
        if read("rev-parse", "HEAD").strip() != sha.encode():
            return None
        if patch != read("diff", "--binary", "--no-ext-diff", "--no-textconv", "--no-renames", "HEAD", "--"):
            return None
        return {"state": "review_required", "head_sha": sha,
                "patch_sha256": hashlib.sha256(patch).hexdigest(), "changed_files": len(paths)}
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        return None
