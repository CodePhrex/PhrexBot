"""Session presentation and read-only project verification."""
from standalone_commands import CommandResult

def verification_worker(dispatch,events):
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
