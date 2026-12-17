import http.client
import socket
from gateway_audit import GatewayAudit, RequestBudget
import threading
import unittest
from time import time
from unittest.mock import Mock
from gateway_auth import Credential,CredentialRegistry,new_credential,credential_digest
from gateway_protocol import CommandRequest,encode_request,decode_response
from standalone_identity import Authorization,Principal,Realm,Grant,Capability
from standalone_dispatch import Dispatcher
from gateway_http import create_server

class GatewayHTTPTests(unittest.TestCase):
    def setUp(self):
        self.secret=new_credential()
        p=Principal(Realm.CLIENT,"gateway","cli")
        self.registry=CredentialRegistry([Credential(credential_digest(self.secret),p,int(time())+60)])
        self.fetch=Mock()
        self.dispatch=Dispatcher(Authorization([Grant(p,Capability.CATALOG)]),fetch=self.fetch)
        self.audit=GatewayAudit()
        self.server=create_server(self.registry,self.dispatch,audit=self.audit,budget=RequestBudget(3,60),request_timeout=0.8)
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={"poll_interval":0.02},daemon=True)
        self.thread.start()
        self.id="a"*32
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join,5)
        self.addCleanup(self.server.shutdown)

    def call(self,command="help",method="POST",path="/v1/command",headers=None,raw=None):
        h={"Authorization":"Bearer "+self.secret,"Content-Type":"application/json"}
        h.update(headers or {})
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        try:
            c.request(method,path,body=encode_request(CommandRequest(self.id,command)) if raw is None else raw,headers=h)
            r=c.getresponse()
            return r.status,r.read(),r.getheaders()
        finally:
            c.close()

    def test_loopback_and_authenticated_command(self):
        self.assertEqual(self.server.server_address[0],"127.0.0.1")
        status,raw,headers=self.call()
        self.assertEqual(status,200)
        self.assertEqual(decode_response(raw,self.id).status,"ok")
        self.assertIn(("Cache-Control","no-store"),headers)
        self.assertFalse(any(k.lower().startswith("access-control-") for k,v in headers))
        self.fetch.assert_not_called()

    def test_denied_and_revoked(self):
        self.assertEqual(self.call(headers={"Authorization":"Bearer "+new_credential()})[0],401)
        status,raw,_=self.call("status")
        self.assertEqual(status,200)
        self.assertEqual(decode_response(raw,self.id).status,"denied")
        self.registry.replace([])
        self.assertEqual(self.call()[0],401)
        self.fetch.assert_not_called()

    def test_origin_host_and_framing(self):
        for h in ({"Origin":"https://example.com"},{"Host":"example.com"},{"Transfer-Encoding":"chunked"},{"Expect":"100-continue"},{"Referer":"http://example.com"},{"Content-Encoding":"gzip"}):
            self.assertEqual(self.call(headers=h)[0],403)
        self.assertEqual(self.call(headers={"Content-Type":"text/plain"})[0],415)
        self.assertEqual(self.call(raw=b"x"*4097)[0],413)
        self.assertEqual(self.call(raw=b'{}')[0],400)
        self.assertEqual(self.call(method="GET")[0],405)
        self.assertEqual(self.call(path="/other")[0],404)
        self.fetch.assert_not_called()

    def test_audit_and_enforced_rate_limit(self):
        self.assertEqual(self.call("help")[0],200)
        self.assertEqual(self.call("status private-alias")[0],200)
        self.assertEqual(self.call("teach secret-text")[0],200)
        self.assertEqual(self.call("help")[0],429)
        events=self.audit.snapshot()
        self.assertEqual([e.outcome for e in events],["ok","denied","unavailable","rate_limited"])
        self.assertEqual([e.action for e in events],["help","status","unknown","help"])
        self.assertNotIn("private-alias",repr(events))
        self.assertNotIn("secret-text",repr(events))
        self.assertNotIn(self.secret,repr(events))
        self.assertEqual(events[0].identity,("client","gateway","cli"))
        self.fetch.assert_not_called()

    def test_connection_deadline_releases_server(self):
        with socket.create_connection(("127.0.0.1",self.server.server_port),timeout=4) as s:
            s.sendall(b"POST /v1/command HTTP/1.1\r\n")
            self.assertEqual(s.recv(1),b"")
        self.assertEqual(self.call()[0],200)
