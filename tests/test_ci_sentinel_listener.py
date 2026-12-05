import hashlib
import hmac
import http.client
import json
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path

from ci_sentinel import IncidentStore, MAX_BODY
from ci_sentinel_listener import make_handler

SECRET=b"test-fixture-only-secret-not-production"

class ListenerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=IncidentStore(Path(self.tmp.name)/"incidents.db")
        self.server=HTTPServer(("127.0.0.1",0),make_handler(self.store,SECRET))
        self.worker=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.worker.start()
        self.addCleanup(self.stop)
        self.body=json.dumps({"action":"completed","repository":{"full_name":"CodePhrex/PhrexDNA"},
            "workflow_run":{"id":987,"run_attempt":1,"head_sha":"a"*40,"status":"completed","conclusion":"failure"}}).encode()
        self.headers={"X-GitHub-Event":"workflow_run","X-Hub-Signature-256":"sha256="+hmac.new(SECRET,self.body,hashlib.sha256).hexdigest()}

    def stop(self):
        self.server.shutdown()
        self.worker.join(timeout=5)
        self.server.server_close()

    def post(self, body=None, headers=None, path="/github/webhook"):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        try:
            c.request("POST",path,self.body if body is None else body,self.headers if headers is None else headers)
            response=c.getresponse()
            return response.status,json.loads(response.read())["status"]
        finally:
            c.close()

    def test_accept_and_deduplicate(self):
        self.assertEqual(self.post(),(202,"accepted"))
        self.assertEqual(self.post(),(200,"duplicate"))
        self.assertEqual(len(self.store.pending()),1)

    def test_bad_signature(self):
        self.assertEqual(self.post(body=self.body+b" "),(403,"rejected"))
        self.assertEqual(self.store.pending(),[])

    def test_wrong_route(self):
        self.assertEqual(self.post(path="/other"),(404,"not_found"))
        self.assertEqual(self.post(body=b"x"*32768,path="/other"),(404,"not_found"))
        self.assertEqual(self.store.pending(),[])

    def test_missing_signature(self):
        self.assertEqual(self.post(headers={"X-GitHub-Event":"workflow_run"}),(400,"invalid_headers"))
        self.assertEqual(self.store.pending(),[])

    def test_oversized_length(self):
        self.assertEqual(self.post(body=b"",headers={**self.headers,"Content-Length":str(MAX_BODY+1)}),(413,"too_large"))

    def test_chunked_rejected(self):
        self.assertEqual(self.post(body=b"",headers={**self.headers,"Transfer-Encoding":"chunked"}),(400,"unsupported_transfer_encoding"))

if __name__=="__main__":
    unittest.main()
