"""Generate a review-only, hash-locked dependency candidate from downloaded wheels.

No package downloads or installation here; CI downloads on an isolated runner
and tests installation with the resulting lock. No production access.
"""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
import subprocess
import zipfile

NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")
VERSION = re.compile(r"[0-9][A-Za-z0-9.!+_-]*")
COMMIT = re.compile(r"[0-9a-f]{40}")


def materialize_requirements(output, commit, *, root="."):
    """Write exact committed requirements bytes to a new sibling CI file.

    Windows checkout line-ending conversion cannot change the dependency input
    or its provenance digest. The original checkout file is never overwritten.
    """
    root, output = Path(root).resolve(), Path(output)
    if not COMMIT.fullmatch(commit) or output.resolve().parent != root:
        raise ValueError("Explicit commit and sibling requirements output required")
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"]).decode("ascii").strip()
    if head != commit:
        raise ValueError("Requirements commit does not match checkout")
    data = subprocess.check_output(["git", "-C", str(root), "show", f"{commit}:requirements.txt"])
    with output.open("xb") as stream:
        stream.write(data)


def _hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_wheel(path):
    if path.suffix != ".whl" or not path.is_file() or path.is_symlink():
        raise ValueError("Only regular wheel files are allowed")
    with zipfile.ZipFile(path) as wheel:
        names = [n for n in wheel.namelist()
                 if re.fullmatch(r"[^/]+\.dist-info/METADATA", n)]
        if len(names) != 1:
            raise ValueError("Wheel must have one package metadata entry")
        info = wheel.getinfo(names[0])
        if info.file_size > 4 * 1024 * 1024:
            raise ValueError("Wheel metadata too large")
        meta = BytesParser().parsebytes(wheel.read(info))
        n, v = meta.get_all("Name", []), meta.get_all("Version", [])
        if (len(n) != 1 or len(v) != 1 or not NAME.fullmatch(n[0])
                or not VERSION.fullmatch(v[0])):
            raise ValueError("Invalid wheel package metadata")
    name = re.sub(r"[-_.]+", "-", n[0]).lower()
    # Cross-check the distribution name and version encoded in the filename.
    parts = path.stem.split("-")
    if (len(parts) not in (5, 6) or re.sub(r"[-_.]+", "-", parts[0]).lower() != name
            or parts[1] != v[0]):
        raise ValueError("Wheel filename and metadata disagree")
    return {"name": name, "version": v[0], "filename": path.name,
            "bytes": path.stat().st_size, "sha256": _hash(path)}


def create_lock(wheelhouse, requirements, output, commit):
    wheelhouse, requirements, output = map(Path, (wheelhouse, requirements, output))
    if not COMMIT.fullmatch(commit):
        raise ValueError("Full source commit required")
    if not wheelhouse.is_dir() or wheelhouse.is_symlink():
        raise ValueError("Explicit regular wheelhouse directory required")
    if not requirements.is_file() or requirements.is_symlink():
        raise ValueError("Regular requirements file required")
    entries = sorted((_read_wheel(path) for path in wheelhouse.iterdir()), key=lambda e: e["name"])
    if not entries or len({e["name"] for e in entries}) != len(entries):
        raise ValueError("Exactly one wheel per resolved distribution required")
    lock = "".join(f'{e["name"]}=={e["version"]} --hash=sha256:{e["sha256"]}\n'
                   for e in entries)
    manifest = {"schema": 1, "kind": "runtime-dependency-candidate-only", "commit": commit,
                "python": platform.python_version(), "platform": sys.platform,
                "machine": platform.machine(), "input_requirements_sha256": _hash(requirements),
                "lock_sha256": hashlib.sha256(lock.encode("utf-8")).hexdigest(),
                "installation_authorized": False, "production_ready": False, "wheels": entries}
    lock_path, manifest_path = output / "requirements.lock", output / "wheel-manifest.json"
    if lock_path.exists() or manifest_path.exists():
        raise FileExistsError("Candidate lock output already exists")
    with lock_path.open("xb") as stream:
        stream.write(lock.encode("utf-8"))
    with manifest_path.open("xb") as stream:
        stream.write((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Lock review-only runtime wheel snapshot")
    parser.add_argument("--wheelhouse", required=True)
    parser.add_argument("--requirements", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    report = create_lock(args.wheelhouse, args.requirements, args.output, args.commit)
    print(json.dumps({"kind": report["kind"], "python": report["python"],
                      "wheels": len(report["wheels"]), "installation_authorized": False}))


if __name__ == "__main__":
    main()
