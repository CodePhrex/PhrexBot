"""Combine same-commit reviewed input components into a staging-only archive.

No interpreter installation, executable launch, service configuration, or host
access. Inputs are CI-produced/reviewed files, not arbitrary external archives.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

from release_source_candidate import verify_candidate
from release_wheelhouse import _read_wheel
from release_wrapper_candidate import PIN, verify_staged


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _regular(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("Regular component file required")
    return path.read_bytes()


def _runtime(root, commit, requirements_hash):
    if (not root.is_dir() or root.is_symlink()
            or {p.name for p in root.iterdir()} != {"wheels", "requirements.lock", "wheel-manifest.json"}):
        raise ValueError("Unexpected runtime candidate inventory")
    manifest = json.loads(_regular(root / "wheel-manifest.json"))
    if (manifest.get("schema") != 1 or manifest.get("kind") != "runtime-dependency-candidate-only"
            or manifest.get("commit") != commit or manifest.get("platform") != "win32"
            or str(manifest.get("machine")).lower() not in ("amd64", "x86_64")
            or not re.fullmatch(r"3\.13\.[0-9]+", str(manifest.get("python")))
            or manifest.get("installation_authorized") is not False
            or manifest.get("production_ready") is not False):
        raise ValueError("Runtime provenance or platform mismatch")
    if manifest.get("input_requirements_sha256") != requirements_hash:
        raise ValueError("Runtime requirements digest differs from committed source bytes")
    wheels = root / "wheels"
    if not wheels.is_dir() or wheels.is_symlink():
        raise ValueError("Regular wheelhouse directory required")
    entries = sorted((_read_wheel(p) for p in wheels.iterdir()), key=lambda x: x["name"])
    if (not entries or len({x["name"] for x in entries}) != len(entries)
            or entries != manifest["wheels"]):
        raise ValueError("Runtime wheel manifest mismatch")
    lock = "".join(f'{x["name"]}=={x["version"]} --hash=sha256:{x["sha256"]}\n'
                   for x in entries).encode("utf-8")
    if _regular(root / "requirements.lock") != lock or _hash(lock) != manifest["lock_sha256"]:
        raise ValueError("Runtime dependency lock mismatch")
    return manifest


def assemble(source, runtime, wrapper, output, *, commit, pin):
    source, runtime, wrapper, output = map(Path, (source, runtime, wrapper, output))
    _regular(source)
    verify_candidate(source, expected_commit=commit)
    with zipfile.ZipFile(source) as archive:
        requirements_hash = _hash(archive.read("app/requirements.txt"))
    runtime_meta = _runtime(runtime, commit, requirements_hash)
    wrapper_meta = verify_staged(wrapper, pin)
    data = {"REVIEW_ONLY.txt": (
                "PHREX Windows x64 staging candidate. Not an installer or production release.\n"
                "Contains source, locked Python dependency wheels, and a verified WinSW wrapper.\n"
                "No interpreter, service configuration, or credentials are provided.\n"
                "Do not copy into or replace an active service. Independent staging review required.\n"
            ).encode("utf-8"),
            "source/phrex-app-source-candidate.zip": _regular(source),
            "runtime/requirements.lock": _regular(runtime / "requirements.lock"),
            "runtime/wheel-manifest.json": _regular(runtime / "wheel-manifest.json"),
            "wrapper/WinSW-x64.exe": _regular(wrapper / "WinSW-x64.exe"),
            "wrapper/LICENSE.txt": _regular(wrapper / "LICENSE.txt"),
            "wrapper/wrapper-manifest.json": (json.dumps(wrapper_meta, indent=2, sort_keys=True)+"\n").encode(),
            "wrapper/wrapper-pin.json": (json.dumps(pin, indent=2, sort_keys=True)+"\n").encode()}
    for entry in runtime_meta["wheels"]:
        filename = entry["filename"]
        if Path(filename).name != filename or not filename.endswith(".whl"):
            raise ValueError("Invalid wheel file name")
        data["runtime/wheels/" + filename] = _regular(runtime / "wheels" / filename)
    # Check copied component bytes against their reviewed digests.
    for entry in runtime_meta["wheels"]:
        if _hash(data["runtime/wheels/" + entry["filename"]]) != entry["sha256"]:
            raise ValueError("Runtime wheel changed during assembly")
    for entry in wrapper_meta["files"]:
        if _hash(data["wrapper/" + entry["filename"]]) != entry["sha256"]:
            raise ValueError("Wrapper component changed during assembly")
    manifest = {"schema": 1, "kind": "windows-x64-staging-candidate-only",
                "commit": commit, "runtime_python": runtime_meta["python"],
                "wrapper_version": wrapper_meta["version"],
                "interpreter_included": False, "service_configuration_included": False,
                "installation_authorized": False, "production_ready": False,
                "files": [{"path": name, "bytes": len(content), "sha256": _hash(content)}
                          for name, content in sorted(data.items())]}
    with output.open("xb") as stream:
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for name, content in sorted(data.items()):
                z.writestr(name, content)
            z.writestr("staging-manifest.json", json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    with zipfile.ZipFile(output) as z:
        expected = {item["path"] for item in manifest["files"]} | {"staging-manifest.json"}
        if set(z.namelist()) != expected or len(z.namelist()) != len(expected):
            raise ValueError("Staging archive inventory mismatch")
        for item in manifest["files"]:
            observed = z.read(item["path"])
            if len(observed) != item["bytes"] or _hash(observed) != item["sha256"]:
                raise ValueError("Staging archive integrity mismatch")
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Assemble review-only Windows staging candidate")
    parser.add_argument("--source", required=True)
    parser.add_argument("--runtime", required=True)
    parser.add_argument("--wrapper", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    result = assemble(args.source, args.runtime, args.wrapper, args.output, commit=args.commit,
                      pin=json.loads(PIN.read_text(encoding="utf-8")))
    print(json.dumps({"kind": result["kind"], "commit": result["commit"],
                      "files": len(result["files"]), "production_ready": False}))


if __name__ == "__main__":
    main()
