"""Controlled end-to-end Sentinel acceptance using real local HTTP and fake external APIs."""
import hashlib
import hmac
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import HTTPServer
from ci_sentinel import IncidentStore
from ci_sentinel_listener import make_handler
from ci_sentinel_outbox import SlackOutbox
from ci_sentinel_repair import RepairQueue
from ci_sentinel_dashboard import snapshot

REPO="CodePhrex/PhrexDNA"
SHA="a"*40
FIX="b"*40
SECRET=b"local-acceptance-fixture-secret-only"

class FixtureEvidence:
    def run(self,repo,run_id):
        assert repo==REPO
        return {"id":run_id,"repository":{"full_name":repo},"head_repository":{"full_name":repo},
                "head_sha":SHA if run_id==101 else FIX,"run_attempt":1,"status":"completed",
                "conclusion":"failure" if run_id==101 else "success",
                "event":"pull_request","pull_requests":[{"number":7}],"workflow_id":12}
    def pr(self,repo,number):
        return {"number":number,"state":"open","draft":False,"base":{"ref":"main","repo":{"full_name":repo}},
                "head":{"sha":self.head,"repo":{"full_name":repo}}}
    def jobs(self,repo,run,attempt):
        return [{"id":1000+run,"run_id":run,"run_attempt":attempt,"status":"completed",
                 "name":"test","conclusion":"failure" if run==101 else "success"}]
    def log(self,repo,job,limit):
        return "AssertionError: controlled fixture"

class Acceptance(unittest.TestCase):
    def test_failure_to_verified_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"sentinel.db"
            store=IncidentStore(path)
            server=HTTPServer(("127.0.0.1",0),make_handler(store,SECRET))
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            body=json.dumps({"action":"completed","repository":{"full_name":REPO},
                  "workflow_run":{"id":101,"run_attempt":1,"head_sha":SHA,"status":"completed","conclusion":"failure"}}).encode()
            headers={"X-GitHub-Event":"workflow_run","X-Hub-Signature-256":"sha256="+hmac.new(SECRET,body,hashlib.sha256).hexdigest()}
            try:
                for expected in (202,200):
                    conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
                    try:
                        conn.request("POST","/github/webhook",body,headers)
                        response=conn.getresponse()
                        self.assertEqual(response.status,expected)
                        response.read()
                    finally:
                        conn.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()
            self.assertEqual(len(store.pending()),1)
            outbox=SlackOutbox(path)
            messages=[]
            def send(channel,text):
                messages.append(text)
                return {"ok":True,"channel":channel,"ts":"fixture-ack"}
            self.assertEqual(outbox.dispatch_one(send),"sent")
            self.assertEqual(SlackOutbox(path).dispatch_one(send),"idle")
            self.assertEqual(len(messages),1)
            api=FixtureEvidence()
            api.head=SHA
            queue=RepairQueue(path)
            calls=[]
            def repair(evidence,key):
                calls.append(key)
                self.assertEqual(evidence["failed_jobs"][0]["classification"],"test_failure")
                return {"status":"accepted","receipt":"fixture-agent"}
            self.assertEqual(queue.dispatch_one(api,lambda _:True,repair,{REPO}),"dispatched")
            self.assertEqual(RepairQueue(path).dispatch_one(api,lambda _:True,repair,{REPO}),"idle")
            self.assertEqual(len(calls),1)
            item=store.pending()[0]
            self.assertFalse(queue.verify_recovery(item,api,102,FIX,12,["test"],7))
            api.head=FIX
            self.assertTrue(queue.verify_recovery(item,api,102,FIX,12,["test"],7))
            row=snapshot(path)["incidents"][0]
            self.assertEqual(row["s_state"],"sent")
            self.assertEqual(row["r_state"],"recovered")

if __name__=="__main__":
    unittest.main()
