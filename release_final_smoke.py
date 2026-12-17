"""Isolated Windows CI smoke checks; never launch the service or live providers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage", required=True)
    p.add_argument("--archive", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    if sys.platform != "win32" or platform.python_version() != "3.13.17" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise ValueError("Expected Windows x64 Python 3.13.17")
    app = Path(a.stage).resolve() / "extracted/app"
    # Compile every packaged app module in memory, including service and worker.
    for path in app.glob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
    # Only catalog commands. No service, Ollama, cloud, credentials or worker.
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "SYSTEMDRIVE", "COMSPEC"
    }}
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")
    for args in (["help"], ["capabilities"], ["--neural", "help"],
                 ["--neural", "capabilities"]):
        run = subprocess.run([sys.executable, "-B", str(app / "standalone_cli.py"), "--json", *args],
                             cwd=app, env=env, capture_output=True, text=True,
                             timeout=30, check=True)
        result = json.loads(run.stdout)
        if result.get("status") != "ok" or not result.get("text"):
            raise ValueError("Extracted CLI catalog smoke failed")
    subprocess.run([sys.executable, "-B", str(app / "release_final_dashboard_smoke.py")],
                   cwd=app, env=env, timeout=30, check=True)
    report = {"commit": a.commit, "python": platform.python_version(),
              "offline_dependencies": "passed", "offline_cli": "passed",
              "offline_dashboard": "passed",
              "source_archive_sha256": hashlib.sha256(Path(a.archive).read_bytes()).hexdigest(),
              "live_service": "not_tested", "live_providers": "not_tested",
              "sentinel_worker": "not_activated"}
    with Path(a.output).open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
    print("Offline extracted candidate smoke passed; live readiness not tested.")


if __name__ == "__main__":
    main()
