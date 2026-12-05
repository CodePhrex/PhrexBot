"""Guarded one-cycle scheduler entry point for an external service timer."""
import os
import re
import json
from pathlib import Path
from neural_memory import NeuralMemory
from research_worker import run_once

def tick(config):
    if any(config.get(k)!="1" for k in ("PHREX_LEARNING_OBJECTIVES_ENABLED","PHREX_RESEARCH_REVIEW_ENABLED","PHREX_RESEARCH_EXECUTION_ENABLED")):
        return {"status":"disabled"}
    team=config.get("SLACK_TEAM_ID","")
    user=config.get("PHREX_RESEARCH_USER","")
    admins={v.strip() for v in config.get("PHREX_ADMIN_USERS","").split(",")}
    path=Path(config.get("PHREX_MEMORY_DB",""))
    if not all(re.fullmatch(r"[A-Z0-9]{1,64}",v) for v in (team,user)) or user not in admins or not path.is_absolute():
        return {"status":"configuration_rejected"}
    if not path.is_file():
        return {"status":"database_unavailable"}
    result=run_once(NeuralMemory(path),team+":"+user,enabled=True)
    # Do not emit subjects, content, lease tokens, or identity.
    return {k:v for k,v in result.items() if k in {"status","objective_id","candidate_id","source_id"}}

if __name__=="__main__":
    import sqlite3
    try:
        result=tick(os.environ)
    except (OSError,ValueError,RuntimeError,sqlite3.Error):
        result={"status":"execution_error"}
    print(json.dumps(result))
