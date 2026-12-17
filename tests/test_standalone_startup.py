import unittest
from queue import Queue
from standalone_session_status import verification_worker
from standalone_commands import CommandResult
from standalone_identity import Principal, Realm, Grant, Capability, Authorization
from standalone_dispatch import Dispatcher
import requests

class StartupTests(unittest.TestCase):
    def dispatcher(self,fetch):
        p=Principal(Realm.CLIENT,"test","client")
        return p,Dispatcher(Authorization([Grant(p,Capability.PROJECT)]),connected=True,repos={"one":"CodePhrex/One","two":"CodePhrex/Two"},token="fake",fetch=fetch)
    def test_all_selected(self):
        seen=[]
        def fetch(repo,endpoint,token):
            seen.append(repo); return []
        p,d=self.dispatcher(fetch)
        self.assertEqual(d.execute(p,"status").status,"ok")
        self.assertEqual(set(seen),{"CodePhrex/One","CodePhrex/Two"})
    def test_partial_failure(self):
        def fetch(repo,endpoint,token):
            if repo.endswith("Two"): raise requests.HTTPError("private")
            return []
        p,d=self.dispatcher(fetch)
        self.assertEqual(d.execute(p,"status").status,"unavailable")
    def test_denied(self):
        def fetch(*args): raise PermissionError("private")
        p,d=self.dispatcher(fetch)
        r=d.execute(p,"status")
        self.assertEqual(r.status,"denied")
        self.assertNotIn("private",r.text)
    def test_worker(self):
        q=Queue()
        verification_worker(lambda cmd: CommandResult("ok","title","operational","private report"),q)
        kind,r=q.get_nowait()
        self.assertEqual(kind,"verification_result")
        self.assertEqual(r.status,"ok")
        self.assertNotIn("private report",r.text)
    def test_worker_failure(self):
        def fail(cmd): raise RuntimeError("secret")
        q=Queue(); verification_worker(fail,q)
        self.assertEqual(q.get_nowait()[1].status,"unavailable")
