import unittest
from unittest.mock import Mock
from gateway_auth import new_credential
from standalone_commands import CommandResult
from standalone_runtime_client import RuntimeClient,read_snapshot
from standalone_cli import main

class RuntimeClientTests(unittest.TestCase):
    def test_fixed_command_and_credential(self):
        secret=new_credential()
        dispatch=Mock(return_value=CommandResult("ok","Test","neutral","snapshot"))
        client=RuntimeClient(18782,lambda:secret,dispatch)
        self.assertEqual(read_snapshot(client).status,"ok")
        dispatch.assert_called_once_with("runtime-health",18782,secret)
    def test_missing_credential(self):
        dispatch=Mock()
        self.assertEqual(read_snapshot(RuntimeClient(18782,lambda:None,dispatch)).status,"unavailable")
        dispatch.assert_not_called()
    def test_error_sanitized(self):
        def fail():
            raise RuntimeError("private detail")
        self.assertNotIn("private detail",read_snapshot(fail).text)
    def test_denial_not_retried(self):
        dispatch=Mock(return_value=CommandResult("denied","Test","warning","Denied"))
        self.assertEqual(read_snapshot(RuntimeClient(18782,new_credential,dispatch)).status,"denied")
        dispatch.assert_called_once()
    def test_invalid_cli_mode(self):
        for args in (["--runtime-port","18782"],["--neural","--runtime-port","18782"],["--neural","--live","--runtime-port","80"]):
            with self.assertRaises(SystemExit) as exc:
                main(args)
            self.assertEqual(exc.exception.code,2)
