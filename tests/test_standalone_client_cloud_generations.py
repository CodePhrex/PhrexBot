import http.client
import unittest
from contextlib import contextmanager
from threading import Thread, Event
from time import monotonic, sleep
from unittest.mock import Mock, patch
from gateway_auth import Credential, credential_digest, new_credential
from gateway_http import create_server
from gateway_protocol import CommandRequest, encode_request, decode_response
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_client_cloud_policy import AUTHORITY
from standalone_client_cloud_rotation import CloudRotation
from standalone_client_cloud_job import CloudJob
from standalone_cloud_verification import CloudObservation
from standalone_dispatch import Dispatcher


class CloudGenerationTests(unittest.TestCase):
    def setUp(self):
        self.wall=1000
        self.ticks=0
        self.secret=new_credential()
        self.principal=Principal(Realm.CLIENT,AUTHORITY,"a"*32)
        credential=Credential(credential_digest(self.secret),self.principal,1600)
        self.rotation=CloudRotation(credential,clock=lambda:self.wall,monotonic_clock=lambda:self.ticks)
        auth=Authorization([Grant(self.principal,Capability.CLIENT_CLOUD_VERIFY)])
        self.verify=Mock(return_value=CloudObservation("inference verified",12,"Groq"))
        self.job=CloudJob(auth,self.principal,self.verify,current=self.rotation.is_current,clock=lambda:self.ticks)
        self.dispatcher=Dispatcher(auth,cloud_job=self.job)
        self.addCleanup(self.rotation.close)
        self.addCleanup(self.job.close)

    def rotate(self, expiry=2000):
        secret=new_credential()
        self.rotation.replace({"version":1,"authority":AUTHORITY,"digest":credential_digest(secret),
                               "subject":self.principal.subject,"expires_at":expiry})
        return secret

    @contextmanager
    def server(self):
        server=create_server(self.rotation.registry,self.dispatcher,cloud_rotation=self.rotation)
        thread=Thread(target=server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(3)
            server.server_close()

    def request(self, port, secret, command):
        ident="a"*32
        conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
        try:
            conn.request("POST","/v1/command",body=encode_request(CommandRequest(ident,command)),
                         headers={"Authorization":"Bearer "+secret,"Content-Type":"application/json"})
            resp=conn.getresponse()
            raw=resp.read()
            return resp.status,decode_response(raw,ident) if resp.status==200 else None
        finally:
            conn.close()

    def wait_verified(self, port, secret):
        end=monotonic()+2
        while monotonic()<end:
            result=self.request(port,secret,"cloud-result")[1]
            if "inference verified" in result.text:
                return result
            sleep(.025)
        self.fail("Probe did not complete")

    def test_admission_captures_authenticated_generation(self):
        old=self.rotation.authenticate("Bearer "+self.secret)
        self.assertEqual((old.principal,old.generation),(self.principal,0))
        secret=self.rotate()
        self.assertIsNone(self.rotation.authenticate("Bearer "+self.secret))
        current=self.rotation.authenticate("Bearer "+secret)
        self.assertEqual(current.generation,1)
        self.assertEqual(current.principal,old.principal)
        self.assertNotEqual(current,old)

    def test_direct_and_stale_dispatch_denied(self):
        self.assertEqual(self.dispatcher.execute(self.principal,"cloud-verify").status,"denied")
        self.rotate()
        self.assertEqual(self.dispatcher.execute(self.principal,"cloud-verify",generation=0).status,"denied")
        self.verify.assert_not_called()

    def test_completed_observation_is_not_inherited(self):
        with self.server() as port:
            self.request(port,self.secret,"cloud-verify")
            self.wait_verified(port,self.secret)
            new=self.rotate()
            self.assertEqual(self.request(port,self.secret,"cloud-result")[0],401)
            self.assertIn("not run",self.request(port,new,"cloud-result")[1].text)
            self.assertIn("cooldown",self.request(port,new,"cloud-verify")[1].text)
            self.ticks=60
            self.request(port,new,"cloud-verify")
            self.wait_verified(port,new)
            self.assertEqual(self.verify.call_count,2)

    def test_rotation_during_inflight_probe_discards_result(self):
        entered,release,finished=Event(),Event(),Event()
        def probe(*args):
            entered.set()
            release.wait(2)
            finished.set()
            return CloudObservation("inference verified",999,"Groq")
        self.verify.side_effect=probe
        with self.server() as port:
            try:
                self.request(port,self.secret,"cloud-verify")
                self.assertTrue(entered.wait(1))
                fresh=self.rotate()
                self.assertEqual(self.request(port,self.secret,"cloud-result")[0],401)
                self.assertIn("not run",self.request(port,fresh,"cloud-result")[1].text)
                self.assertIn("busy",self.request(port,fresh,"cloud-verify")[1].text)
                release.set()
                self.assertTrue(finished.wait(1))
                self.assertIn("not run",self.request(port,fresh,"cloud-result")[1].text)
                self.assertNotIn("999ms",self.request(port,fresh,"cloud-result")[1].text)
                self.verify.assert_called_once()
            finally:
                release.set()

    @patch("standalone_client_cloud_job.Thread")
    def test_queued_probe_cannot_start_after_rotation(self, worker):
        lease=self.rotation.authenticate("Bearer "+self.secret)
        self.job.execute(lease.principal,"cloud-verify",generation=lease.generation)
        self.rotate()
        args=worker.call_args.kwargs
        args["target"](*args["args"])
        self.verify.assert_not_called()
        self.assertIn("not run",self.job.execute(self.principal,"cloud-result",generation=1).text)

    def test_rotation_between_http_revalidation_and_dispatch(self):
        original=self.rotation.authenticate
        count=0
        def authenticate(header):
            nonlocal count
            admission=original(header)
            count+=1
            if count==2:
                self.rotate()
            return admission
        with patch.object(self.rotation,"authenticate",side_effect=authenticate):
            with self.server() as port:
                self.assertEqual(self.request(port,self.secret,"cloud-verify")[0],401)
                self.verify.assert_not_called()

    @patch("standalone_client_cloud_job.Thread")
    def test_revoked_queued_probe_is_not_executed(self, worker):
        lease=self.rotation.authenticate("Bearer "+self.secret)
        self.job.execute(lease.principal,"cloud-verify",generation=lease.generation)
        self.rotation.revoke()
        args=worker.call_args.kwargs
        args["target"](*args["args"])
        self.verify.assert_not_called()
        self.assertEqual(self.job.execute(self.principal,"cloud-result",generation=0).status,"denied")

    def test_rotation_scope_requires_matching_registry(self):
        from gateway_auth import CredentialRegistry
        with self.assertRaises(ValueError):
            create_server(CredentialRegistry(),self.dispatcher,cloud_rotation=self.rotation)
