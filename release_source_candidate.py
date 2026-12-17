"""Create a deterministic, non-installable app-source candidate from Git HEAD.

No deployment, credential access, wrapper binary, configuration, state or host
operations. Manifest hashes prove internal consistency, not artifact provenance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

from standalone_client_cloud_preflight import CLIENT_MODULES, SERVICE_MODULES

DOCS = (
    "README.md", "docs/STANDALONE.md", "docs/CLOUD_VERIFICATION_ACCEPTANCE.md",
    "docs/CLOUD_HOST_MANAGEMENT_DESIGN.md", "deploy/windows/README.md",
    "docs/SENTINEL_FINAL_ACCEPTANCE.md",
)
DASHBOARD_ASSETS = frozenset(("sentinel_ui/sentinel.html", "sentinel_ui/sentinel.js",
                              "sentinel_ui/sentinel.css"))
REQUIRED = {"requirements.txt", "bot.py", "service_entry.py", "runtime_paths.py",
            "service_config.py", "runtime_lock.py", "runtime_launcher.py",
            *SERVICE_MODULES, *CLIENT_MODULES, *DASHBOARD_ASSETS,
            "standalone_knowledge_policy.py", "standalone_knowledge_credentials.py",
            "standalone_knowledge_status.py", "standalone_knowledge_gateway.py",
            "standalone_knowledge_client.py"}
MANIFEST = "manifest.json"
APP_SOURCE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\.py")
SHA = re.compile(r"[0-9a-f]{40}")


def _git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def _selected(source):
    return (source in DOCS or source in DASHBOARD_ASSETS or source == "requirements.txt"
            or bool(APP_SOURCE.fullmatch(source)))


def _target(source):
    return source if source in DOCS else "app/" + source


def _allowed_target(path):
    return path in DOCS or (path.startswith("app/") and _selected(path[4:])
                           and path[4:] not in DOCS)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _entry(path, data):
    return {"path": path, "bytes": len(data), "sha256": _digest(data)}


def _write(archive, path, data):
    info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def build_candidate(root, output):
    """Read only committed files from a single pinned commit; do not copy a dirty tree."""
    root, output = Path(root), Path(output)
    commit = _git(root, "rev-parse", "HEAD").decode("ascii").strip()
    if not SHA.fullmatch(commit):
        raise ValueError("Invalid reviewed Git commit")
    tree = _git(root, "ls-tree", "-rz", commit)
    selected = {}
    for item in tree.split(b"\0"):
        if not item:
            continue
        meta, raw_path = item.split(b"\t", 1)
        source = raw_path.decode("utf-8")
        if not _selected(source):
            continue
        mode, kind, oid = meta.split()
        if mode not in (b"100644", b"100755") or kind != b"blob":
            raise ValueError("Non-regular release source file")
        selected[source] = oid.decode("ascii")
    if not (REQUIRED | set(DOCS)).issubset(selected):
        raise ValueError("Required source candidate files missing")
    data = {_target(source): _git(root, "cat-file", "blob", oid)
            for source, oid in sorted(selected.items())}
    manifest = {"schema": 1, "commit": commit, "kind": "app-source-candidate-only",
                "installation_authorized": False, "production_ready": False,
                "files": [_entry(path, content) for path, content in sorted(data.items())]}
    # Exclusive creation: never overwrite an existing archive.
    with output.open("xb") as stream:
        with zipfile.ZipFile(stream, "w") as archive:
            for path, content in sorted(data.items()):
                _write(archive, path, content)
            _write(archive, MANIFEST,
                   (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    verify_candidate(output, expected_commit=commit)
    return manifest


def verify_candidate(path, *, expected_commit):
    """Verify expected commit label, inventory, hashes and absence of extra entries.

    This is an internal consistency check for a reviewed candidate, not signature
    verification or authentication of an untrusted external ZIP.
    """
    if not SHA.fullmatch(expected_commit):
        raise ValueError("Expected full commit SHA")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or MANIFEST not in names:
            raise ValueError("Invalid candidate inventory")
        manifest = json.loads(archive.read(MANIFEST))
        if (manifest.get("schema") != 1 or manifest.get("commit") != expected_commit
                or manifest.get("kind") != "app-source-candidate-only"
                or manifest.get("installation_authorized") is not False
                or manifest.get("production_ready") is not False):
            raise ValueError("Invalid candidate manifest")
        entries = manifest["files"]
        declared = [entry["path"] for entry in entries]
        if (len(set(declared)) != len(declared) or set(names) != set(declared) | {MANIFEST}
                or not all(_allowed_target(name) for name in declared)
                or not ({_target(name) for name in REQUIRED} | set(DOCS)).issubset(declared)):
            raise ValueError("Candidate file set mismatch")
        for entry in entries:
            content = archive.read(entry["path"])
            if entry != _entry(entry["path"], content):
                raise ValueError("Candidate file hash mismatch")
        return manifest


def main():
    parser = argparse.ArgumentParser(description="Build review-only PHREX app source candidate")
    parser.add_argument("--root", default=".")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = build_candidate(args.root, args.output)
    print(json.dumps({"commit": result["commit"], "files": len(result["files"]),
                      "kind": result["kind"], "installation_authorized": False,
                      "production_ready": False}, sort_keys=True))


if __name__ == "__main__":
    main()
