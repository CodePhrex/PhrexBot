"""PS-02C: experimental loopback-only HTTP command adapter.

Explicit host-owned credentials and dispatcher. No automatic startup, browser
access, Slack tokens, persistent state or production service registration.
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
from gateway_auth import CredentialRegistry
from gateway_protocol import decode_request, encode_response, MAX_REQUEST_BYTES
from standalone_dispatch import Dispatcher
import re
import socket
from threading import Timer
from time import monotonic
from gateway_audit import GatewayAudit, RequestBudget

def create_server(registry, dispatcher, *, port=0, audit=None, budget=None, request_timeout=5, cloud_rotation=None):
    if type(registry) is not CredentialRegistry or type(dispatcher) is not Dispatcher:
        raise ValueError("Explicit gateway dependencies required")
    if cloud_rotation is not None:
        from standalone_client_cloud_rotation import CloudRotation
        if type(cloud_rotation) is not CloudRotation or cloud_rotation.registry is not registry:
            raise ValueError("Explicit matching cloud rotation required")
    def authenticate(header):
        return registry.authenticate(header) if cloud_rotation is None else cloud_rotation.authenticate(header)
    if type(port) is not int or not 0<=port<=65535:
        raise ValueError("Invalid port")

    audit=GatewayAudit() if audit is None else audit
    budget=RequestBudget() if budget is None else budget
    if type(audit) is not GatewayAudit or type(budget) is not RequestBudget:
        raise ValueError("Invalid gateway controls")
    if type(request_timeout) not in (int,float) or not 0.1<=request_timeout<=30:
        raise ValueError("Invalid request deadline")

    class Handler(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.0"
        def setup(self):
            super().setup()
            self.connection.settimeout(min(3,request_timeout))
            self.deadline=monotonic()+request_timeout
            self.timer=Timer(request_timeout,self.expire)
            self.timer.daemon=True
            self.timer.start()
        def expire(self):
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        def finish(self):
            self.timer.cancel()
            super().finish()
        def log_message(self,*args):
            pass
        def reply(self,status,body):
            self.close_connection=True
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Connection","close")
            self.end_headers()
            try:
                self.wfile.write(body)
            except OSError:
                pass
        def reject(self,status):
            self.reply(status,b'{"error":"Request rejected"}')
        def do_POST(self):
            self.close_connection=True
            if self.path!="/v1/command":
                return self.reject(404)
            if self.client_address[0]!="127.0.0.1":
                return self.reject(403)
            hosts=self.headers.get_all("Host",[])
            if hosts!=["127.0.0.1:"+str(self.server.server_port)]:
                return self.reject(403)
            if any(k in self.headers for k in ("Origin","Referer","Sec-Fetch-Site","Transfer-Encoding","Expect","Content-Encoding","Upgrade")):
                return self.reject(403)
            auth=self.headers.get_all("Authorization",[])
            if len(auth)!=1:
                return self.reject(401)
            admission=authenticate(auth[0])
            if admission is None:
                return self.reject(401)
            principal=admission if cloud_rotation is None else admission.principal
            if self.headers.get_all("Content-Type",[])!=["application/json"]:
                return self.reject(415)
            lengths=self.headers.get_all("Content-Length",[])
            if len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,4}",lengths[0]):
                return self.reject(400)
            length=int(lengths[0])
            if not 1<=length<=MAX_REQUEST_BYTES:
                return self.reject(413)
            try:
                raw=self.rfile.read(length)
                if len(raw)!=length:
                    return self.reject(400)
                request=decode_request(raw)
            except (OSError,ValueError):
                return self.reject(400)
            # Revalidate after reading the body, including expiration/revocation.
            if authenticate(auth[0])!=admission:
                return self.reject(401)
            if monotonic()>=self.deadline:
                return self.reject(408)
            if not budget.admit():
                audit.record(request.request_id,principal,request.command,"rate_limited",0)
                return self.reject(429)
            started=monotonic()
            outcome="error"
            try:
                if cloud_rotation is None:
                    result=dispatcher.execute(principal,request.command)
                else:
                    result=dispatcher.execute(principal,request.command,generation=admission.generation)
                body=encode_response(request.request_id,result)
                outcome=result.status
            except Exception:
                body=None
            finally:
                elapsed=min(86400000,int((monotonic()-started)*1000))
                audit.record(request.request_id,principal,request.command,outcome,elapsed)
            if body is None:
                return self.reject(500)
            if monotonic()>=self.deadline:
                return
            # Reject credentials revoked or expired during command execution.
            if authenticate(auth[0])!=admission:
                return self.reject(401)
            self.reply(200,body)
        def do_GET(self):
            self.reject(405)
        do_OPTIONS=do_GET
        do_HEAD=do_GET
        do_PUT=do_GET
        do_DELETE=do_GET
        do_PATCH=do_GET
        def send_error(self,code,message=None,explain=None):
            self.reject(code)

    class LocalServer(HTTPServer):
        allow_reuse_address=False
        request_queue_size=4
        def handle_error(self,request,client_address):
            # Never print request material or an exception with secrets.
            pass

    server=LocalServer(("127.0.0.1",port),Handler)
    server.gateway_audit=audit
    return server
