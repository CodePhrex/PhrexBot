"""Loopback-only GitHub webhook listener; deploy behind an authenticated TLS proxy."""
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from ci_sentinel import IncidentStore, Rejected, MAX_BODY

def make_handler(store, secret):
    if len(secret)<32:
        raise ValueError("webhook secret must contain at least 32 bytes")
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, *args):
            pass  # Never log request headers, payloads or URL parameters.

        def reply(self, code, state):
            data=json.dumps({"status":state}).encode()
            self.send_response(code)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Connection","close")
            self.end_headers()
            self.close_connection=True
            self.wfile.write(data)

        def do_POST(self):
            if self.path!="/github/webhook":
                return self.reply(404,"not_found")
            if self.headers.get_all("Transfer-Encoding"):
                return self.reply(400,"unsupported_transfer_encoding")
            lengths=self.headers.get_all("Content-Length",[])
            if len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0])>10:
                return self.reply(400,"invalid_length")
            length=int(lengths[0])
            if length>MAX_BODY:
                return self.reply(413,"too_large")
            if len(self.headers.get_all("X-Hub-Signature-256",[]))!=1 or len(self.headers.get_all("X-GitHub-Event",[]))!=1:
                return self.reply(400,"invalid_headers")
            try:
                body=self.rfile.read(length)
                if len(body)!=length:
                    return self.reply(400,"incomplete_body")
                state=store.ingest(body,dict(self.headers.items()),secret)
            except TimeoutError:
                return self.reply(408,"timeout")
            except Rejected:
                return self.reply(403,"rejected")
            except (sqlite3.Error, OverflowError):
                return self.reply(503,"unavailable")
            return self.reply(202 if state=="accepted" else 200,state)
    return Handler

def main():
    secret=os.environ.get("PHREX_CI_WEBHOOK_SECRET","").encode()
    if len(secret)<32:
        raise SystemExit("Configure PHREX_CI_WEBHOOK_SECRET securely before starting")
    store=IncidentStore(os.environ.get("PHREX_CI_DB","ci-incidents.sqlite3"))
    port=int(os.environ.get("PHREX_CI_PORT","8787"))
    with HTTPServer(("127.0.0.1",port),make_handler(store,secret)) as server:
        print("CI Sentinel listening on loopback",flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
