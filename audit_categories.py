"""Human-readable projections of sanitized audit events; never forward to Slack."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from threading import Lock
from audit_viewer import render

_LOCK = Lock()
_FILES = frozenset(("commands", "security", "intelligence", "performance", "errors"))

def categories(event):
    if event.startswith("resource_"):
        return ("performance", "errors") if event in ("resource_warning", "resource_critical", "resource_sample_failed") else ("performance",)
    result = ["commands"]
    if event.startswith("workspace_authorization_"):
        result.append("security")
    if event.startswith(("execution_", "provider_")) or event == "queue_rejected":
        result.append("intelligence")
    if event in ("provider_attempt_completed", "provider_attempt_failed", "execution_completed", "execution_failed", "execution_cancelled", "slack_response_delivered", "slack_response_delivered_failed"):
        result.append("performance")
    if event.endswith("_failed") or event in ("workspace_authorization_denied", "queue_rejected"):
        result.append("errors")
    return tuple(result)

def project_event(record, folder):
    """Only render existing sanitized record fields, with UTC and no ANSI controls."""
    line = render(record, color=False, emoji=False, utc=True)
    for name in categories(record["event"]):
        if name not in _FILES:
            continue
        try:
            path = Path(folder) / (name + ".log")
            logger = logging.getLogger("phrex.audit_projection." + name)
            with _LOCK:
                if not logger.handlers:
                    handler = RotatingFileHandler(path, maxBytes=2*1024*1024, backupCount=3, encoding="utf-8")
                    handler.setFormatter(logging.Formatter("%(message)s"))
                    logger.addHandler(handler)
                    logger.setLevel(logging.INFO)
                    logger.propagate = False
            logger.info(line)
        except Exception:
            logging.getLogger("phrex.audit").warning("Audit projection unavailable")
