"""Trusted fixture only: never accepts or executes repository candidate code."""
import subprocess
from pathlib import Path

IMAGE="sha256:d497f3e5689c500c07dd6c13dee73cd21ed4da604e09ecd99059843c09ab8cd6"
FLAGS=("--rm","--pull=never","--network=none","--cap-drop=ALL",
       "--security-opt=no-new-privileges","--read-only","--user=65534:65534",
       "--memory=512m","--cpus=1","--pids-limit=128","--timeout=30")
# Fixed, reviewed fixture programs only. No candidate-controlled arguments.
BASELINE="def add(a,b): return a-b\nassert add(2,3)==5\n"
CANDIDATE="def add(a,b): return a+b\nassert add(2,3)==5\n"

def fixture_command(wsl):
    if not Path(wsl).is_absolute() or Path(wsl).name.lower()!="wsl.exe":
        raise ValueError("absolute WSL executable required")
    return [wsl,"-d","Ubuntu-24.04","-u","sentinel","--cd","/home/sentinel",
            "--exec","podman","run","-i",*FLAGS,IMAGE,"python","-"]

def probe(wsl, run=subprocess.run):
    """Compare a known failing baseline and known passing fix in separate containers."""
    command=fixture_command(wsl)
    try:
        results=[]
        for source in (BASELINE,CANDIDATE):
            result=run(command,input=source.encode(),stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,timeout=45,check=False)
            results.append(result.returncode)
        return {"fixture_passed":results==[1,0],"baseline_exit":results[0],
                "candidate_exit":results[1],"production_enabled":False}
    except (OSError,subprocess.SubprocessError):
        return {"fixture_passed":False,"production_enabled":False}
