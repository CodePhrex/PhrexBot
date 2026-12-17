"""Validate same-run staging artifacts and package an offline review candidate.

Only for isolated CI workspaces. Does not execute either bundled executable,
register a service, load credentials, or contact providers.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile
import zipfile

from release_integrated_candidate import _runtime
from release_source_candidate import verify_candidate
from release_wrapper_candidate import PIN, verify_staged

PYTHON_VERSION = "3.13.17"
INSTALLER = "python-3.13.17-amd64.exe"
INSTALLER_SHA256 = "5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190"
FIXED = {
    "REVIEW_ONLY.txt", "source/phrex-app-source-candidate.zip",
    "runtime/requirements.lock", "runtime/wheel-manifest.json",
    "wrapper/WinSW-x64.exe", "wrapper/LICENSE.txt",
    "wrapper/wrapper-manifest.json", "wrapper/wrapper-pin.json",
}
WHEEL = re.compile(r"runtime/wheels/[A-Za-z0-9_.+-]+\.whl")
MANIFEST = "staging-manifest.json"


def evidence(path, data):
    return {"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _put(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def _inventory(z):
    names = z.namelist()
    if len({n.casefold() for n in names}) != len(names):
        raise ValueError("Duplicate or case-colliding archive paths")
    return set(names)


def stage(archive, output, commit, *, pin, python_version=PYTHON_VERSION):
    """Validate all nested component bytes before publishing a fresh CI directory."""
    output = Path(output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError("Fresh staging directory required")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp) / "verified"
        root.mkdir()
        with zipfile.ZipFile(archive) as z:
            names = _inventory(z)
            if not FIXED | {MANIFEST} <= names or any(
                n not in FIXED | {MANIFEST} and not WHEEL.fullmatch(n) for n in names
            ):
                raise ValueError("Unexpected staging inventory")
            m = json.loads(z.read(MANIFEST))
            if (m.get("schema") != 1 or m.get("commit") != commit
                or m.get("kind") != "windows-x64-staging-candidate-only"
                or m.get("runtime_python") != python_version
                or any(m.get(k) is not False for k in (
                    "interpreter_included", "service_configuration_included",
                    "installation_authorized", "production_ready"))):
                raise ValueError("Staging provenance or readiness mismatch")
            observed = []
            for n in sorted(names - {MANIFEST}):
                data = z.read(n)
                observed.append(evidence(n, data))
                _put(root, n, data)
            if observed != m["files"]:
                raise ValueError("Staging manifest hash or inventory mismatch")
            _put(root, MANIFEST, z.read(MANIFEST))
        source = root / "source/phrex-app-source-candidate.zip"
        verify_candidate(source, expected_commit=commit)
        with zipfile.ZipFile(source) as z:
            _inventory(z)
            req = evidence("requirements.txt", z.read("app/requirements.txt"))["sha256"]
            runtime = _runtime(root / "runtime", commit, req)
            if runtime["python"] != python_version:
                raise ValueError("Runtime Python version mismatch")
            for name in z.namelist():
                # Source verifier has already restricted all path names.
                if name.startswith("app/"):
                    stem = Path(name).stem.upper()
                    if stem in {"CON", "PRN", "AUX", "NUL"} or re.fullmatch(r"(COM|LPT)[1-9]", stem):
                        raise ValueError("Reserved Windows path")
                _put(root / "extracted", name, z.read(name))
        wrapper = root / "wrapper"
        if json.loads((wrapper / "wrapper-pin.json").read_bytes()) != pin:
            raise ValueError("Wrapper pin differs from reviewed checkout")
        # Verify exactly the executable and license in a separate clean directory.
        check = Path(tmp) / "wrapper"
        check.mkdir()
        for name in ("WinSW-x64.exe", "LICENSE.txt"):
            _put(check, name, (wrapper / name).read_bytes())
        wm = verify_staged(check, pin)
        if wm != json.loads((wrapper / "wrapper-manifest.json").read_bytes()) or wm["version"] != m["wrapper_version"]:
            raise ValueError("Wrapper manifest mismatch")
        root.rename(output)
    return m


def package(archive, installer, report, output, commit, *, installer_sha=INSTALLER_SHA256):
    """Package only verified component bytes; the CI acceptance report is explicit."""
    installer = Path(installer)
    if not installer.is_file() or installer.is_symlink():
        raise ValueError("Regular installer component required")
    data = installer.read_bytes()
    if evidence(INSTALLER, data)["sha256"] != installer_sha:
        raise ValueError("Python installer checksum mismatch")
    report_bytes = Path(report).read_bytes()
    acceptance = json.loads(report_bytes)
    expected = {"commit": commit, "python": PYTHON_VERSION,
                "offline_dependencies": "passed", "offline_cli": "passed",
                "offline_dashboard": "passed",
                "source_archive_sha256": evidence("archive", Path(archive).read_bytes())["sha256"],
                "live_service": "not_tested", "live_providers": "not_tested",
                "sentinel_worker": "not_activated"}
    if acceptance != expected:
        raise ValueError("Missing or inconsistent isolated acceptance evidence")
    files = {
        "phrex-windows-staging-candidate.zip": Path(archive).read_bytes(),
        "interpreter/" + INSTALLER: data,
        "ci-acceptance.json": report_bytes,
        "REVIEW_ONLY.txt": (
            "PHREX final Windows x64 review candidate; not a production installer.\n"
            "Offline dependency, CLI and synthetic dashboard checks passed in isolated CI.\n"
            "Python installer is a hash-verified component, not executed in CI.\n"
            "No live service configuration, credentials or activation authorization included.\n"
            "See docs/SENTINEL_FINAL_ACCEPTANCE.md in the nested source archive.\n"
        ).encode(),
    }
    manifest = {"schema": 1, "kind": "final-windows-review-candidate-only",
                "commit": commit, "python": PYTHON_VERSION,
                "interpreter_installer_included": True,
                "service_configuration_included": False,
                "installation_authorized": False, "production_ready": False,
                "files": [evidence(n, b) for n, b in sorted(files.items())]}
    with Path(output).open("xb") as stream, zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in files.items():
            z.writestr(n, b)
        z.writestr("final-manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    with zipfile.ZipFile(output) as z:
        if _inventory(z) != set(files) | {"final-manifest.json"}:
            raise ValueError("Final archive inventory mismatch")
        if any(evidence(e["path"], z.read(e["path"])) != e for e in manifest["files"]):
            raise ValueError("Final archive checksum mismatch")
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("stage", "package"))
    p.add_argument("--archive", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--installer")
    p.add_argument("--report")
    a = p.parse_args()
    if a.mode == "stage":
        result = stage(a.archive, a.output, a.commit, pin=json.loads(PIN.read_bytes()))
    else:
        if not a.installer or not a.report:
            p.error("package requires installer and isolated acceptance report")
        result = package(a.archive, a.installer, a.report, a.output, a.commit)
    print(json.dumps({"kind": result["kind"], "commit": result["commit"], "production_ready": False}))


if __name__ == "__main__":
    main()
