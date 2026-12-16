"""Bounded, host-owned asynchronous cloud probe for a single authorized client."""
from threading import Lock, Thread
from time import monotonic
from standalone_commands import CommandResult
from standalone_client_cloud_policy import require_client_probe

_STATES = frozenset({"inference verified", "inference unverified", "not configured", "busy"})
_PROVIDERS = frozenset({"Groq", "Gemini", "OpenRouter", "Cerebras"})
COOLDOWN_SECONDS = 60


def _result(state, provider=None, elapsed=None):
    text = f"Cloud verification: {state}\nProvider: {provider or 'unavailable'}\n"
    text += f"Observation elapsed: {elapsed}ms" if elapsed is not None else "Observation elapsed: unavailable"
    return CommandResult("ok", "PHREX | Cloud verification", "neutral", text)


def observation_result(observation):
    try:
        state, provider, elapsed = observation.state, observation.provider, observation.elapsed_ms
        if type(state) is not str or state not in _STATES:
            raise ValueError()
        if provider is not None and (type(provider) is not str or provider not in _PROVIDERS):
            raise ValueError()
        if elapsed is not None and (type(elapsed) is not int or not 0 <= elapsed <= 86400000):
            raise ValueError()
        if state == "inference verified" and (provider is None or elapsed is None or elapsed > 45000):
            raise ValueError()
        return _result(state, provider, elapsed)
    except Exception:
        return _result("inference unverified")


class CloudJob:
    def __init__(self, authorization, principal, verify, *, current, clock=monotonic):
        require_client_probe(authorization, principal)
        if not callable(verify) or not callable(current) or not callable(clock):
            raise ValueError("Explicit cloud job dependencies required")
        self._auth, self._principal = authorization, principal
        self._verify, self._current, self._clock = verify, current, clock
        self._lock = Lock()
        self._closed = False
        self._running = False
        self._next = None
        self._result_generation = None
        self._result = _result("not run")

    def close(self):
        with self._lock:
            self._closed = True
            self._result_generation = None
            self._result = _result("not run")

    def execute(self, principal, action, *, generation=None):
        try:
            require_client_probe(self._auth, principal)
            if principal != self._principal:
                raise PermissionError()
        except PermissionError:
            return CommandResult("denied", "PHREX | Cloud verification", "critical", "Cloud verification not authorized.")
        with self._lock:
            if self._closed or type(generation) is not int or not self._current(generation):
                return CommandResult("denied", "PHREX | Cloud verification", "critical", "Cloud verification not authorized.")
            if self._result_generation != generation:
                self._result = _result("not run")
                self._result_generation = None
            if action == "cloud-result":
                return self._result
            if action != "cloud-verify":
                return CommandResult("unavailable", "PHREX | Cloud verification", "warning", "Unsupported cloud command.")
            if self._running:
                return _result("running" if self._result_generation == generation else "busy")
            now = self._clock()
            if self._next is not None and now < self._next:
                return _result("cooldown")
            self._next = now + COOLDOWN_SECONDS
            self._running = True
            self._result_generation = generation
            self._result = _result("running")
        try:
            Thread(target=self._run, args=(generation,), daemon=True, name="phrex-client-cloud-probe").start()
        except RuntimeError:
            with self._lock:
                self._running = False
                if not self._closed and self._current(generation):
                    self._result = _result("inference unverified")
            return _result("inference unverified")
        return _result("running")

    def _run(self, generation):
        result = _result("inference unverified")
        try:
            with self._lock:
                if self._closed or not self._current(generation):
                    return
            result = observation_result(self._verify(self._auth, self._principal))
        except Exception:
            result = _result("inference unverified")
        finally:
            with self._lock:
                self._running = False
                if not self._closed and self._current(generation) and self._result_generation == generation:
                    self._result = result
                elif self._result_generation == generation:
                    self._result_generation = None
                    self._result = _result("not run")
