"""Verify staged WinSW release and license against a reviewed pin.

No download, execution, installation, service access, or production approval.
The CI workflow fetches the exact official URLs into its isolated workspace.
"""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import re

PIN = Path(__file__).resolve().parent / "deploy/windows/wrapper-candidate.json"


def _observe(path, expected):
    digest = expected["sha256"]
    if (type(digest) is not str or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or type(expected["size"]) is not int or expected["size"] <= 0):
        raise ValueError("Invalid reviewed wrapper pin")
    if not path.is_file() or path.is_symlink() or path.stat().st_size != expected["size"]:
        raise ValueError("Candidate file missing or size mismatch")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    if not hmac.compare_digest(h.hexdigest(), digest):
        raise ValueError("Candidate checksum mismatch")
    return {"filename": path.name, "bytes": expected["size"], "sha256": digest}


def verify_staged(directory, pin):
    directory = Path(directory)
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError("Regular candidate directory required")
    if (pin["schema"] != 1 or pin["installation_authorized"] is not False
            or pin["production_ready"] is not False):
        raise ValueError("Review-only candidate pin required")
    c = pin["candidate"]
    if (c["filename"] != "WinSW-x64.exe" or c["license"]["filename"] != "LICENSE.txt"
            or c["architecture"] != "x64"):
        raise ValueError("Unexpected candidate file name or architecture")
    if {p.name for p in directory.iterdir()} != {"WinSW-x64.exe", "LICENSE.txt"}:
        raise ValueError("Unexpected candidate inventory")
    files = [_observe(directory / "WinSW-x64.exe", c),
             _observe(directory / "LICENSE.txt", c["license"])]
    return {"schema": 1, "kind": "wrapper-candidate-only", "version": c["version"],
            "architecture": c["architecture"], "source_commit": c["source_commit"],
            "digest_reference": c["digest_reference"], "files": files,
            "installation_authorized": False, "production_ready": False}


def main():
    parser = argparse.ArgumentParser(description="Verify staged review-only WinSW candidate")
    parser.add_argument("--directory", required=True)
    args = parser.parse_args()
    directory = Path(args.directory)
    manifest = verify_staged(directory, json.loads(PIN.read_text(encoding="utf-8")))
    with (directory / "wrapper-manifest.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"kind": manifest["kind"], "version": manifest["version"],
                      "verified_files": len(manifest["files"]), "production_ready": False}))


if __name__ == "__main__":
    main()
