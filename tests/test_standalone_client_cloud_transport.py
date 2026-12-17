import http.client
import unittest
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch
from gateway_auth import Credential, credential_digest, new_credential
from gateway_protocol import CommandRequest, encode_request, decode_response
from standalone_identity import Principal, Realm
from standalone_client_cloud_policy import AUTHORITY
from standalone_cloud_verification import CloudVerifier, CloudObservation
from standalone_client_cloud_transport import cloud_transport
from standalone_runtime_transport import diagnostic_transport


class CloudTransportTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        self.ticks = 0
        self.secret = new_credential()
        self.principal = Principal(Realm.CLIENT, AUTHORITY, "a"*32)
        self.credential = Credential(credential_digest(self.secret), self.principal, 1600)
        self.verifier = CloudVerifier(None)

    def transport(self):
        return cloud_transport(credential=self.credential, verifier=self.verifier,
                               clock=lambda:self.now, monotonic_clock=lambda:self.ticks)

    def request(self, port, command, secret=None):
        ident = "b"*32
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request("POST", "/v1/command", body=encode_request(CommandRequest(ident,command)),
                headers={"Authorization":"Bearer "+(self.secret if secret is None else secret),
                         "Content-Type":"application/json"})
            response=conn.getresponse()
            body=response.read()
            return response.status, decode_response(body,ident) if response.status==200 else None
        finally:
            conn.close()

    def wait_result(self, port):
        end=monotonic()+2
        while monotonic()<end:
            result=self.request(port,"cloud-result")[1]
            if "Cloud verification: running" not in result.text:
                return result
            sleep(.025)
        self.fail("Job did not finish")

    def test_scope_async_results_and_cooldown(self):
        entered, release=Event(), Event()
        def probe(*args):
            entered.set()
            release.wait(2)
            return CloudObservation("inference verified", 125, "Groq")
        with patch.object(self.verifier,"verify_client",side_effect=probe) as mocked:
            with self.transport() as port:
                try:
                    self.assertEqual(self.request(port,"cloud-verify",new_credential())[0],401)
                    for command in ("runtime-health","status","help"):
                        self.assertEqual(self.request(port,command)[1].status,"denied")
                    self.assertEqual(self.request(port,"cloud-verify arbitrary")[1].status,"unavailable")
                    mocked.assert_not_called()
                    self.assertIn("not run",self.request(port,"cloud-result")[1].text)
                    self.assertIn("running",self.request(port,"cloud-verify")[1].text)
                    self.assertTrue(entered.wait(1))
                    self.assertIn("running",self.request(port,"cloud-verify")[1].text)
                    self.assertIn("running",self.request(port,"cloud-result")[1].text)
                    release.set()
                    result=self.wait_result(port)
                    self.assertIn("inference verified",result.text)
                    self.assertIn("Groq",result.text)
                    self.assertIn("125ms",result.text)
                    self.assertIn("cooldown",self.request(port,"cloud-verify")[1].text)
                    mocked.assert_called_once()
                finally:
                    release.set()

    def test_diagnostics_credentials_cannot_start_cloud(self):
        diag_secret=new_credential()
        diag_credential=Credential(credential_digest(diag_secret),
                                   Principal(Realm.CLIENT,"runtime-diagnostics","test"),1600)
        with self.transport() as port:
            self.assertEqual(self.request(port,"cloud-verify",diag_secret)[0],401)
        with diagnostic_transport(credential=diag_credential, snapshot=lambda: {},
                                  clock=lambda:self.now) as port:
            self.assertEqual(self.request(port,"cloud-verify",diag_secret)[1].status,"denied")

    def test_expiry_denies_start_and_result(self):
        with patch.object(self.verifier,"verify_client") as probe:
            with self.transport() as port:
                self.now=1600
                self.assertEqual(self.request(port,"cloud-verify")[0],401)
                self.assertEqual(self.request(port,"cloud-result")[0],401)
                probe.assert_not_called()

    def test_bad_principal_and_expiry_rejected_before_bind(self):
        self.credential=Credential(credential_digest(self.secret),
                                   Principal(Realm.CLIENT,"runtime-diagnostics","a"*32),1600)
        with self.assertRaises(PermissionError):
            with self.transport(): pass
        self.credential=Credential(credential_digest(self.secret),self.principal,4601)
        with self.assertRaises(ValueError):
            with self.transport(): pass

    def test_malformed_observation_does_not_leak(self):
        with patch.object(self.verifier,"verify_client",
                          return_value=CloudObservation("inference verified",1,"private reply")):
            with self.transport() as port:
                self.request(port,"cloud-verify")
                result=self.wait_result(port)
                self.assertIn("inference unverified",result.text)
                self.assertNotIn("private reply",result.text)

    def test_expiry_during_inflight_probe_hides_result(self):
        entered, release=Event(), Event()
        def probe(*args):
            entered.set()
            release.wait(2)
            return CloudObservation("inference verified", 125, "Groq")
        with patch.object(self.verifier,"verify_client",side_effect=probe):
            with self.transport() as port:
                try:
                    self.request(port,"cloud-verify")
                    self.assertTrue(entered.wait(1))
                    self.now=1600
                    release.set()
                    self.assertEqual(self.request(port,"cloud-result")[0],401)
                finally:
                    release.set()

    def test_static_transport_expiry_survives_wall_clock_rollback(self):
        with self.transport() as port:
            self.assertEqual(self.request(port,"cloud-result")[0],200)
            self.now=900
            self.ticks=600
            self.assertEqual(self.request(port,"cloud-verify")[0],401)
            self.assertEqual(self.request(port,"cloud-result")[0],401)
