"""Single-flight diagnostic worker with owner-bound in-memory result retrieval."""
import logging
from threading import Lock, Thread
from time import monotonic
from uuid import uuid4
from inference_health import probe

_lock = Lock()
_active = None
_started = None
_results = {}
_log = logging.getLogger("phrex.audit")

def handle(command, *, user, team, expected_team, administrators, model, respond):
    global _active, _started
    if not user or user == "*" or not expected_team or team != expected_team or user not in administrators:
        respond(text="Administrator access required.", response_type="ephemeral")
        return
    owner = (team, user)
    with _lock:
        if command == "health inference result":
            item = _results.get(owner)
            message = item if item else "No diagnostic result in this runtime."
            if item and _active and item == f"Diagnostic {_active}: running.":
                message += f" Elapsed {int(monotonic()-_started)}s; completion not yet confirmed."
        elif _active is not None:
            message = "Diagnostic already running."
        else:
            ref = uuid4().hex[:12]
            _active = ref
            _started = monotonic()
            if len(_results) >= 128 and owner not in _results:
                _results.pop(next(iter(_results)))
            _results[owner] = f"Diagnostic {ref}: running."
            message = None
    if message is not None:
        respond(text=message, response_type="ephemeral")
        return

    def deliver(text):
        try:
            respond(text=text, response_type="ephemeral")
        except Exception:
            _log.warning("Inference diagnostic response delivery failed")

    def run():
        global _active, _started
        start = monotonic()
        deliver(f"PHREX | Local inference diagnostic started. Reference: {ref}. Retrieve with /phrex health inference result.")
        try:
            result = probe(user=user, team=team, expected_team=expected_team,
                           administrators=administrators, model=model)
        except Exception:
            result = "AI inference: diagnostic failed"
        final = f"Diagnostic {ref}: {result}; elapsed {int((monotonic()-start)*1000)}ms"
        with _lock:
            _results[owner] = final
            _active = None
            _started = None
        deliver(final)

    try:
        Thread(target=run, daemon=True, name="phrex-inference-diagnostic").start()
    except RuntimeError:
        with _lock:
            _active = None
            _started = None
            failure = f"Diagnostic {ref}: worker unavailable."
            _results[owner] = failure
        deliver(failure)
