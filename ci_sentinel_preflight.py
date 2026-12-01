"""Local, read-only readiness probe. Does not launch services or print secrets."""
import json
import os
import shutil
import subprocess
from pathlib import Path

def executable(name, candidates=()):
    found=shutil.which(name)
    if found:
        return found
    for path in candidates:
        if Path(path).is_file():
            return str(path)
    return None

def readiness():
    program=os.environ.get("ProgramFiles",r"C:\Program Files")
    gh=executable("gh",[Path(program)/"GitHub CLI"/"gh.exe"])
    git=executable("git",[Path(program)/"Git"/"cmd"/"git.exe"])
    codex=executable("codex",[Path(os.environ.get("APPDATA",""))/"npm"/"codex.cmd"])
    authenticated=False
    if gh:
        try:
            result=subprocess.run([gh,"api","user","--jq",".login"],capture_output=True,
                text=True,timeout=15,check=False)
            authenticated=result.returncode==0 and bool(result.stdout.strip())
        except (OSError,subprocess.TimeoutExpired):
            pass
    return {"git_available":bool(git),"github_cli_available":bool(gh),
            "github_authenticated":authenticated,"coding_agent_detected":bool(codex),
            "webhook_secret_configured":len(os.environ.get("PHREX_CI_WEBHOOK_SECRET","").encode())>=32,
            "slack_token_configured":bool(os.environ.get("SLACK_BOT_TOKEN")),
            "database_path_configured":bool(os.environ.get("PHREX_CI_DB")),
            "repair_dispatch_enabled":False,"live_event_delivery_verified":False}

if __name__=="__main__":
    print(json.dumps(readiness(),indent=2))
