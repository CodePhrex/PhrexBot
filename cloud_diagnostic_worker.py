"""Slack cloud diagnostic; called only after trusted workspace authentication."""
from threading import Lock, Thread
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_cloud_authorization import verify_cloud

VERIFY = "health cloud"
RESULT = "health cloud result"
_MAX_RESULTS = 128
_STATES = frozenset({"not configured", "busy", "inference verified", "inference unverified"})


class CloudDiagnosticWorker:
    def __init__(self, verifier, *, expected_team, administrators, allowed_users):
        self._verifier = verifier
        self._team = expected_team
        self._admins = frozenset(administrators)
        self._users = frozenset(allowed_users)
        self._lock = Lock()
        self._active = False
        self._results = {}

    def handle(self, command, *, user, team, respond):
        def deliver(message):
            try:
                respond(text=message, response_type="ephemeral")
            except Exception:
                # A failed Slack delivery must not strand the worker.
                pass

        if (not self._team or team != self._team or not user or user == "*"
                or user not in self._admins or user not in self._users):
            deliver("Cloud verification not authorized.")
            return
        try:
            principal = Principal(Realm.SLACK, team, user)
        except ValueError:
            deliver("Cloud verification not authorized.")
            return
        if command not in (VERIFY, RESULT):
            deliver("Use /phrex health cloud or /phrex health cloud result.")
            return
        auth = Authorization([Grant(principal, Capability.CLOUD_VERIFY)])
        owner = principal.key
        with self._lock:
            if command == RESULT:
                message = self._results.get(owner, "No cloud diagnostic result in this runtime.")
            elif self._active:
                message = "Cloud diagnostic already running."
            else:
                self._active = True
                if len(self._results) >= _MAX_RESULTS and owner not in self._results:
                    self._results.pop(next(iter(self._results)))
                self._results[owner] = "Cloud diagnostic running; completion not yet confirmed."
                message = None
        if message is not None:
            deliver(message)
            return

        def finish(message):
            with self._lock:
                self._results[owner] = message
                self._active = False
            deliver(message)

        def run():
            deliver("PHREX | Cloud diagnostic started. Retrieve with /phrex health cloud result.")
            try:
                result = verify_cloud(self._verifier, auth, principal,
                                      expected_team=self._team, administrators=self._admins)
                state = result.state if result.state in _STATES else "inference unverified"
                message = "PHREX | Cloud diagnostic: " + state
                if type(result.elapsed_ms) is int and result.elapsed_ms >= 0:
                    message += f"; elapsed {result.elapsed_ms}ms"
                message += ". One configured provider only; not end-to-end readiness."
            except Exception:
                message = "PHREX | Cloud diagnostic: inference unverified."
            finish(message)

        try:
            Thread(target=run, daemon=True, name="phrex-cloud-diagnostic").start()
        except RuntimeError:
            finish("PHREX | Cloud diagnostic worker unavailable.")
