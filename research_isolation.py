"""Process-isolated research acquisition with a bounded parent wait."""
import json
import os
from pathlib import Path
import subprocess
import sys
from dataclasses import asdict

def acquire_bounded(source_id, *, timeout=30):
    from source_intake import source_url, intake
    source_url(source_id)
    if type(timeout) is not int or not 5 <= timeout <= 60:
        raise ValueError("Invalid acquisition timeout")
    # Pass only the approved source ID and a minimal environment; no bot tokens.
    env = {k:os.environ[k] for k in ("SystemRoot","WINDIR","TEMP","TMP","LANG","LC_ALL") if k in os.environ}
    command = [sys.executable, "-I", str(Path(__file__).resolve()), "--child", source_id]
    try:
        result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=timeout, check=True)
    except subprocess.TimeoutExpired:
        raise TimeoutError("Research acquisition exceeded execution limit") from None
    except (subprocess.CalledProcessError, OSError):
        raise RuntimeError("Research acquisition failed") from None
    if len(result.stdout)>200000:
        raise ValueError("Invalid research worker response")
    try:
        data=json.loads(result.stdout)
        if data["source_id"] != source_id:
            raise ValueError("Research identity mismatch")
        candidate=intake(source_id,data["url"],data["title"],data["content"])
        if candidate.digest != data["digest"]:
            raise ValueError("Research digest mismatch")
        return candidate
    except (TypeError,KeyError,ValueError) as exc:
        raise ValueError("Invalid research worker response") from None

def _child(source_id):
    from research_transport import acquire
    print(json.dumps(asdict(acquire(source_id)),ensure_ascii=True))

if __name__ == "__main__":
    if len(sys.argv)!=3 or sys.argv[1]!="--child":
        sys.exit(2)
    # Isolated mode omits the script directory. Restore only the trusted app path.
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    _child(sys.argv[2])
