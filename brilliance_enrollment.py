"""Atomic curriculum enrollment for reviewed, routable objectives only."""
from datetime import datetime,timezone
from uuid import uuid4
from brilliance_curriculum import LINUX
from brilliance_routes import reviewed_route
from source_intake import source_url
from learning_objectives import LearningObjectives
from access_policy import require_screened_text

def eligibility(subject):
    if not isinstance(subject,str) or subject.strip().casefold()!="linux":
        raise ValueError("Unknown curriculum")
    ready,blocked=[],[]
    for domain,items in LINUX:
        for item in items:
            route=reviewed_route(item)
            if route is None:
                blocked.append(item)
            else:
                source_url(route)
                ready.append(item)
    return ready,blocked

def enroll(memory,scope,subject,*,confirm=False):
    scope=LearningObjectives._scope(scope)
    ready,blocked=eligibility(subject)
    if confirm is not True:
        raise ValueError("Explicit confirmation required")
    ready=[require_screened_text(s) for s in ready]
    LearningObjectives(memory)
    now=datetime.now(timezone.utc).isoformat()
    created,existing=[],[]
    with memory._db() as db:
        db.execute("BEGIN IMMEDIATE")
        missing=[]
        for item in ready:
            row=db.execute("SELECT id FROM learning_objectives WHERE scope=? AND subject=? COLLATE NOCASE AND state='queued'",(scope,item)).fetchone()
            if row:
                existing.append(row["id"])
            else:
                missing.append(item)
        count=db.execute("SELECT COUNT(*) FROM learning_objectives WHERE scope=?",(scope,)).fetchone()[0]
        if count+len(missing)>100:
            raise ValueError("Learning objective capacity reached")
        for item in missing:
            ident=uuid4().hex
            db.execute("INSERT INTO learning_objectives VALUES (?,?,?,?,?,?)",(ident,scope,item,"queued",now,now))
            created.append(ident)
    return {"created":created,"existing":existing,"blocked":blocked}

def enrollment_command(memory,scope,arg):
    words=arg.casefold().split()
    if words==["enroll","linux"]:
        ready,blocked=eligibility("linux")
        return "Linux enrollment preview: "+str(len(ready))+" routable; "+str(len(blocked))+" blocked. Routable: "+", ".join(ready)+". Use /phrex learn enroll Linux confirm to enroll only routable objectives."
    if words==["enroll","linux","confirm"]:
        result=enroll(memory,scope,"linux",confirm=True)
        return "Linux enrollment: "+str(len(result["created"]))+" newly queued; "+str(len(result["existing"]))+" existing; "+str(len(result["blocked"]))+" blocked. No knowledge published."
    return "Usage: /phrex learn enroll Linux [confirm]"
