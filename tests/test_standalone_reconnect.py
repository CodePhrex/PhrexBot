import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from standalone_commands import CommandResult
from standalone_reconnect import ProjectConnection


class ReconnectTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.opens = []
        self.closes = []
        self.requests = []
        self.status = "ok"

    @contextmanager
    def factory(self, *, projects, github_token):
        self.opens.append((projects, github_token))
        try:
            yield SimpleNamespace(port=len(self.opens), secret="synthetic")
        finally:
            self.closes.append(True)

    def dispatch(self, command, port, secret):
        self.requests.append((command, port))
        return CommandResult(self.status, "Test", "neutral", "Test")

    def connection(self, reload_token=None):
        return ProjectConnection(["phrexbot"], "initial", self.factory, self.dispatch,
                                 reload_token=reload_token, clock=lambda: self.now)

    def test_saved_renewal_closes_old_and_preserves_scope(self):
        with self.connection(lambda: "fresh") as c:
            c("status")
            self.now = c.RENEW_AFTER
            self.assertEqual(c("status").status, "ok")
            self.assertEqual(self.opens, [(("phrexbot",), "initial"), (("phrexbot",), "fresh")])
            self.assertEqual(self.closes, [True])
        self.assertEqual(len(self.closes), 2)

    def test_manual_expiration_no_renewal(self):
        with self.connection() as c:
            self.now = c.RENEW_AFTER
            self.assertEqual(c("status").status, "unavailable")
            self.assertEqual(self.requests, [])

    def test_denial_no_replay_or_renewal(self):
        with self.connection(lambda: "fresh") as c:
            self.status = "denied"
            self.assertEqual(c("status").status, "denied")
            self.now = c.RENEW_AFTER
            self.assertEqual(c("status").status, "denied")
            self.assertEqual(len(self.requests), 1)
            self.assertEqual(len(self.opens), 1)

    def test_reload_failure_backoff_and_limit(self):
        attempts = []
        def fail():
            attempts.append(True)
            raise OSError("private detail")
        with self.connection(fail) as c:
            self.now = c.RENEW_AFTER
            for i in range(3):
                result = c("status")
                self.assertEqual(result.status, "unavailable")
                self.assertNotIn("private detail", result.text)
                c("status")
                self.now += 180
            c("status")
            self.assertEqual(len(attempts), 3)
            self.assertEqual(self.requests, [])
