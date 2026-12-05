"""Local-only audit records. Never persist raw request or response text."""
import json
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime, timezone
from threading import Lock
from time import monotonic
from uuid import uuid4
import re
from runtime_paths import data_root

_LOCK = Lock()
_COMMANDS = frozenset("status builds progress digest alerts approvals security tasks dashboard queue executing health cancel retry history metrics diagnostics performance providers help teach remember recall correct forget knowledge memory ingest documents inbox search explain learn master brilliance nexus experience".split())
_PROJECT_COMMANDS = frozenset("status builds progress digest alerts approvals security".split())
_PROVIDER_MODES = frozenset("health quota metrics timing benchmark dashboard".split())

def identifier(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Z0-9]{1,64}", value) else None

def classify(value, repos):
    if not isinstance(value, str):
        return "unknown", {}
    parts = value.strip().lower().split()
    if not parts:
        return "help", {}
    name = parts[0]
    if name not in _COMMANDS:
        return ("greeting" if value.strip().lower() in ("hello", "hi", "hey", "thanks", "thank you") else "conversation"), {}
    args = {}
    if len(parts) == 2:
        arg = parts[1]
        if name in _PROJECT_COMMANDS and arg in repos and re.fullmatch(r"[a-z0-9_.-]{1,100}", arg):
            args["project"] = arg
        elif name in ("metrics", "diagnostics", "performance") and re.fullmatch(r"[0-9]{1,2}", arg) and 1 <= int(arg) <= 30:
            args["days"] = int(arg)
        elif name in ("cancel", "retry") and re.fullmatch(r"[0-9a-f]{12}", arg):
            args["target_request"] = arg
        elif name == "providers" and arg in _PROVIDER_MODES:
            args["mode"] = arg
        elif name == "health" and arg == "inference":
            args["mode"] = "inference"
    elif name == "health" and parts == ["health", "inference", "result"]:
        args["mode"] = "inference result"
    return name, args

def write_event(record):
    """Best effort; failure does not change command behavior."""
    try:
        logger = logging.getLogger("phrex.command_audit")
        with _LOCK:
            if not logger.handlers:
                folder = data_root() / "logs"
                folder.mkdir(parents=True, exist_ok=True)
                handler = RotatingFileHandler(folder / "audit.jsonl", maxBytes=5*1024*1024, backupCount=5, encoding="utf-8")
                handler.setFormatter(logging.Formatter("%(message)s"))
                logger.addHandler(handler)
                logger.setLevel(logging.INFO)
                logger.propagate = False
        logger.info(json.dumps(record, ensure_ascii=True, separators=(",", ":")))
        from audit_categories import project_event
        project_event(record, data_root() / "logs")
    except Exception:
        logging.getLogger("phrex.audit").warning("Command audit unavailable")

class CommandAudit:
    def __init__(self, body, repos, allowed, administrator):
        self.started = monotonic()
        self.request_id = uuid4().hex[:12]
        name, args = classify(body.get("text", ""), repos if allowed else {})
        self.base = dict(schema=1, source="slack", request_id=self.request_id,
                         actor_id=identifier(body.get("user_id")), workspace_id=identifier(body.get("team_id")),
                         command=name, arguments=args if allowed else {},
                         role="administrator" if allowed and administrator else "member" if allowed else "unauthorized")
        self.emit("command_received")
        self.emit("workspace_authorization_granted" if allowed else "workspace_authorization_denied")

    def emit(self, event, **fields):
        from provider_audit import ENGINES, FAILURES
        extra = {}
        if isinstance(fields.get("engine"), str) and fields["engine"] in ENGINES:
            extra["engine"] = fields["engine"]
        model = fields.get("model")
        if isinstance(model, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", model) and event == "provider_model_selected":
            extra["model"] = model
        if isinstance(fields.get("failure_code"), str) and fields["failure_code"] in FAILURES:
            extra["failure_code"] = fields["failure_code"]
        for key in ("duration_ms", "queue_ms"):
            value = fields.get(key)
            if type(value) is int and 0 <= value <= 86400000:
                extra[key] = value
        write_event(dict(self.base, timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                         event=event, elapsed_ms=round((monotonic()-self.started)*1000), **extra))

    def delivery(self, target, event):
        def wrapped(*args, **kwargs):
            try:
                result = target(*args, **kwargs)
            except Exception:
                self.emit(event+"_failed")
                raise
            self.emit(event)
            return result
        return wrapped
