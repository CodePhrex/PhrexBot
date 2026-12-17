import json
import unittest
from contextlib import ExitStack, contextmanager
from unittest.mock import Mock
from cloud_provider import GroqProvider
from standalone_cloud_verification import CloudVerifier
from standalone_client_cloud_credentials import issue
from standalone_runtime_credentials import issue as issue_diagnostics
from standalone_client_cloud_registration import register_cloud_verification
from standalone_client_cloud_policy import AUTHORITY


class CloudRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.audit=Mock()
        self.events=[]
        self.session=Mock()
        self.quota=Mock()
        self.provider=GroqProvider("test-key",session=self.session,quota=self.quota)
        self.verifier=CloudVerifier(self.provider)
        self.descriptor=issue(deliver=Mock(),clock=lambda:1000)
        self.env={"PHREX_STANDALONE_CLOUD_ENABLED":"true","PHREX_CLOUD_ENABLED":"true",
                  "PHREX_STANDALONE_CLOUD_PORT":"18790",
                  "PHREX_STANDALONE_CLOUD_DESCRIPTOR":json.dumps(self.descriptor)}

    @contextmanager
    def transport(self, **kwargs):
        self.events.append(kwargs)
        try:
            yield kwargs["port"]
        finally:
            self.events.append("closed")

    def register(self, stack, **kwargs):
        return register_cloud_verification(stack,env=self.env,audit=self.audit,
            **(dict(verifier=self.verifier,transport=self.transport,clock=lambda:1000) | kwargs))

    def assert_rejected(self, **kwargs):
        with ExitStack() as stack:
            self.assertIsNone(self.register(stack,**kwargs))
        self.assertEqual(self.events,[])
        self.session.post.assert_not_called()
        self.quota.reserve.assert_not_called()

    def test_disabled_default_no_effect(self):
        self.env.pop("PHREX_STANDALONE_CLOUD_ENABLED")
        self.assert_rejected()
        self.audit.warning.assert_not_called()

    def test_provider_explicitly_enabled_and_configured(self):
        self.env["PHREX_CLOUD_ENABLED"]="false"
        self.assert_rejected()
        self.env["PHREX_CLOUD_ENABLED"]="true"
        self.assert_rejected(verifier=CloudVerifier(None))
        self.assert_rejected(verifier=CloudVerifier(GroqProvider("key",session=self.session)))

    def test_register_cleanup_and_shared_verifier_no_probe(self):
        with ExitStack() as stack:
            self.assertEqual(self.register(stack),18790)
            self.assertIs(self.events[0]["verifier"],self.verifier)
            self.assertEqual(self.events[0]["credential"].principal.authority,AUTHORITY)
            self.session.post.assert_not_called()
            self.quota.reserve.assert_not_called()
        self.assertEqual(self.events[-1],"closed")
        self.audit.info.assert_called_once_with("Standalone cloud verification transport registered; inference not tested")

    def test_bad_ports_and_collision(self):
        for port in ("0","65536","not-port"):
            self.env["PHREX_STANDALONE_CLOUD_PORT"]=port
            self.assert_rejected()
        self.env.update(PHREX_STANDALONE_CLOUD_PORT="18790",
                        PHREX_RUNTIME_DIAGNOSTICS_ENABLED="true",PHREX_RUNTIME_DIAGNOSTICS_PORT="18790")
        self.assert_rejected()

    def test_invalid_expired_and_cross_scope_descriptor(self):
        for raw in ("private raw token","x"*1025,json.dumps(issue_diagnostics(deliver=Mock(),clock=lambda:1000)),
                    json.dumps(dict(self.descriptor,expires_at=1000))):
            self.env["PHREX_STANDALONE_CLOUD_DESCRIPTOR"]=raw
            self.assert_rejected()
        self.assertNotIn("private raw token",repr(self.audit.mock_calls))

    def test_same_static_diagnostic_digest_rejected(self):
        diag=issue_diagnostics(deliver=Mock(),clock=lambda:1000)
        diag["digest"]=self.descriptor["digest"]
        self.env.update(PHREX_RUNTIME_DIAGNOSTICS_ENABLED="true",PHREX_RUNTIME_DIAGNOSTICS_PORT="18782",
                        PHREX_RUNTIME_DIAGNOSTICS_DESCRIPTOR=json.dumps(diag))
        self.assert_rejected()

    def test_bind_failure_is_sanitized_and_other_lifecycle_continues(self):
        self.assert_rejected(transport=Mock(side_effect=OSError("private details")))
        self.audit.warning.assert_called_once_with("Standalone cloud verification transport unavailable")
        self.assertNotIn("private details",repr(self.audit.mock_calls))

    def test_bad_bound_port_closes_partial_transport(self):
        @contextmanager
        def wrong_port(**kwargs):
            try:
                yield 18791
            finally:
                self.events.append("closed")
        with ExitStack() as stack:
            self.assertIsNone(self.register(stack,transport=wrong_port))
            self.assertEqual(self.events,["closed"])

    def test_actual_registration_does_not_start_probe(self):
        import http.client
        import socket
        from gateway_protocol import CommandRequest, encode_request, decode_response
        secret_delivery=Mock()
        descriptor=issue(deliver=secret_delivery,clock=lambda:1000)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        self.env.update(PHREX_STANDALONE_CLOUD_PORT=str(port),
                        PHREX_STANDALONE_CLOUD_DESCRIPTOR=json.dumps(descriptor))
        ident="a"*32
        with ExitStack() as stack:
            self.assertEqual(register_cloud_verification(stack,env=self.env,verifier=self.verifier,
                audit=self.audit,clock=lambda:1000),port)
            conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
            try:
                conn.request("POST","/v1/command",body=encode_request(CommandRequest(ident,"cloud-result")),
                    headers={"Authorization":"Bearer "+secret_delivery.call_args.args[0],
                             "Content-Type":"application/json"})
                response=conn.getresponse()
                self.assertEqual(response.status,200)
                self.assertIn("Cloud verification: not run",decode_response(response.read(),ident).text)
            finally:
                conn.close()
        self.session.post.assert_not_called()
        self.quota.reserve.assert_not_called()
