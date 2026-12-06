"""Session presentation and read-only project verification."""
from standalone_commands import CommandResult

def verification_worker(dispatch,events,core=None):
    if core is not None:
        try: model="inventory verified" if core.model_available() else "inventory unavailable"
        except Exception: model="inventory unavailable"
        events.put(("model_verification",model))
    if dispatch is None:
        events.put(("verification_result",CommandResult("unavailable","Project verification","neutral","Project routing disabled.")))
        return
    try:
        result=dispatch("status")
        if type(result) is not CommandResult: raise ValueError("Invalid report")
    except Exception:
        result=CommandResult("unavailable","Project verification","warning","Project gateway verification unavailable.")
    # Do not send repository reports to the model or saved conversation.
    events.put(("verification_result",CommandResult(result.status,"Project verification",result.tone,"Selected repository pull-request read: "+result.status)))

def project_state(status):
    if status=="ok": return "last report succeeded"
    if status=="denied": return "last report denied"
    return "unverified"

def ready_label(enabled,state):
    if not enabled: return "READY | Local session"
    return "READY | Connected session | "+state

def readiness_role(enabled,state):
    if not enabled: return "SYSTEM"
    return {"last report succeeded":"SUCCESS","last report denied":"ERROR","checking":"PROCESSING"}.get(state,"WARNING")

def status_rows(enabled,state,saved,service_text,model="not probed",credential="not applicable"):
    rows=[("PHREX","PHREX | Component readiness"),
          ("SUCCESS" if model=="inventory verified" else "WARNING","Neural Core: "+model+"; inference not verified by inventory"),
          ("TELEMETRY","Neural Cloud: not enabled in this runtime"),
          (readiness_role(enabled,state),"Project gateway: "+(state if enabled else "disabled")),
          ("WARNING","Sentinel: production readiness not verified"),
          ("SYSTEM","Conversations: "+("persistent (plaintext)" if saved else "session only")),
          ("SYSTEM","Credential source: "+credential)]
    for line in service_text.splitlines():
        role="SYSTEM"
        if line=="Windows service state: running": role="SUCCESS"
        elif line.startswith("Windows service state:"): role="WARNING"
        rows.append((role,line))
    return tuple(rows)

def session_status(enabled,state,saved,service_text):
    return "\n".join((
        "PHREX | Session capabilities",
        "Neural Core: local-only; inference readiness not probed",
        "Neural Cloud: not enabled in this runtime",
        "Project gateway: "+(state if enabled else "disabled"),
        "Sentinel: production readiness not verified",
        "Conversations: "+("persistent (plaintext)" if saved else "session only"),
        service_text,
    ))
