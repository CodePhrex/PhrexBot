"""Strict local event adapter. Input is asserted metadata, not authenticated evidence."""
import hashlib
import json
import re
from experience_store import ExperienceStore
from learning_objectives import LearningObjectives

EVENTS={
    ("phrex","diagnostic_completed"):("diagnostic","success"),
    ("phrex","diagnostic_failed"):("diagnostic","failure"),
    ("phrex","deployment_completed"):("deployment","success"),
    ("phrex","deployment_failed"):("deployment","failure"),
    ("phrex","service_health_passed"):("service_health","success"),
    ("phrex","service_health_failed"):("service_health","failure"),
}
FIELDS=frozenset({"schema","source","event","operation_id","duration_ms"})
REQUIRED=FIELDS-{"duration_ms"}

def ingest_event(memory,scope,event,*,enabled=False):
    scope=LearningObjectives._scope(scope)
    if enabled is not True:
        return {"status":"disabled"}
    if type(event) is not dict or not REQUIRED<=event.keys() or not event.keys()<=FIELDS:
        raise ValueError("Invalid event envelope")
    if type(event["schema"]) is not int or event["schema"]!=1:
        raise ValueError("Unsupported event schema")
    source,name=event["source"],event["event"]
    if type(source) is not str or type(name) is not str or (source,name) not in EVENTS:
        raise ValueError("Unsupported event classification")
    operation=event["operation_id"]
    if type(operation) is not str or not re.fullmatch(r"[a-f0-9]{32}",operation):
        raise ValueError("Invalid operation identity")
    duration=event.get("duration_ms")
    if duration is not None and (type(duration) is not int or not 0<=duration<=86400000):
        raise ValueError("Invalid event duration")
    kind,outcome=EVENTS[source,name]
    # One terminal observation per source, operation, and category.
    # Opposite terminal outcomes conflict rather than silently replacing history.
    ref=hashlib.sha256(json.dumps(["experience-v1",source,kind,operation],separators=(",",":")).encode()).hexdigest()
    ident,created=ExperienceStore(memory).record(scope,source=source,event_ref=ref,kind=kind,outcome=outcome,duration_ms=duration,enabled=True)
    return {"status":"recorded" if created else "duplicate","experience_id":ident}
