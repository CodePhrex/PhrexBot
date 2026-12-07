"""Bounded renewal of explicitly authorized read-only local gateway sessions."""
from contextlib import ExitStack
from threading import Lock
from time import monotonic
from standalone_commands import CommandResult


class ProjectConnection:
    # Renew just before the local gateway's fixed one-hour expiration.
    RENEW_AFTER = 3500
    RETRY_DELAY = 60
    MAX_FAILURES = 3

    def __init__(self, projects, token, factory, dispatch, *, reload_token=None, clock=monotonic):
        self.projects = tuple(projects)
        self._initial_token = token
        self._factory = factory
        self._dispatch = dispatch
        self._reload = reload_token
        self._clock = clock
        self._lock = Lock()
        self._stack = ExitStack()
        self._session = None
        self._renew_at = 0
        self._retry_at = 0
        self._failures = 0
        self._closed = False
        self._denied = False

    def _open(self, token):
        if not token:
            raise ValueError("Credential unavailable")
        started = self._clock()
        self._session = self._stack.enter_context(self._factory(projects=self.projects, github_token=token))
        self._renew_at = started + self.RENEW_AFTER

    def __enter__(self):
        try:
            self._open(self._initial_token)
        finally:
            self._initial_token = None
        return self

    def __exit__(self, *exc):
        with self._lock:
            self._closed = True
            self._session = None
            self._stack.close()

    def _result(self, status, message):
        return CommandResult(status, "PHREX | Project connection", "warning", message)

    def __call__(self, command):
        with self._lock:
            if self._closed:
                return self._result("unavailable", "Project connection closed.")
            if self._denied:
                return self._result("denied", "Authorization denied; restart to reauthenticate.")
            now = self._clock()
            if self._session is None or now >= self._renew_at:
                if self._reload is None:
                    return self._result("unavailable", "Session expiration approaching; restart to reauthenticate.")
                if self._failures >= self.MAX_FAILURES:
                    return self._result("unavailable", "Reconnection limit reached; restart to reauthenticate.")
                if now < self._retry_at:
                    return self._result("unavailable", "Reconnection cooling down.")
                self._session = None
                try:
                    self._stack.close()
                    self._open(self._reload())
                except (OSError, ValueError):
                    self._failures += 1
                    self._retry_at = self._clock() + self.RETRY_DELAY * self._failures
                    return self._result("unavailable", "Project reconnection unsuccessful.")
                self._failures = 0
            result = self._dispatch(command, self._session.port, self._session.secret)
            # Never replay a denied request or renew as a response to denial.
            if result.status == "denied":
                self._denied = True
            return result
