import hashlib
import json
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from queue import Queue
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from gateway_auth import credential_digest, new_credential
from standalone_cli import connected, main, offline
from standalone_commands import CommandResult
from standalone_capabilities import COMMANDS, resolve
from standalone_dispatch import Dispatcher
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_knowledge_client import KnowledgeClient, knowledge_worker
from standalone_knowledge_credentials import issue, parse_descriptor
from standalone_knowledge_gateway import knowledge_transport, register_knowledge_status
from standalone_knowledge_policy import action, ACTIONS
from standalone_knowledge_status import make_status

TEAM, USER, OTHER = "T001", "U001", "U002"
SCOPE, FOREIGN = TEAM + ":" + USER, TEAM + ":" + OTHER
NOW = 1000

class KnowledgeStatusTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "memory # database.sqlite3"
        self.env = {"PHREX_MEMORY_DB": str(self.path), "PHREX_NEXUS_ENABLED": "1",
                    "PHREX_LEARNING_OBJECTIVES_ENABLED": "1"}
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE knowledge(scope, content);
                CREATE TABLE nexus_edges(scope);
                CREATE TABLE nexus_evidence(scope);
                CREATE TABLE learning_objectives(id,scope,subject,state,created_at);
                CREATE TABLE learning_leases(objective_id,scope,outcome,attempts,expires_at);
                CREATE TABLE research_candidates(id,objective_id,scope);
                CREATE TABLE research_reviews(candidate_id,scope,decision);
            """)
            db.executemany("INSERT INTO knowledge VALUES (?,?)", [(SCOPE,"PRIVATE"),(FOREIGN,"OTHER SECRET")])
            db.executemany("INSERT INTO nexus_edges VALUES (?)", [(SCOPE,), (FOREIGN,), (FOREIGN,)])
            db.executemany("INSERT INTO nexus_evidence VALUES (?)", [(SCOPE,), (FOREIGN,), (FOREIGN,)])
            db.executemany("INSERT INTO learning_objectives VALUES (?,?,?,?,?)", [
                ("a",SCOPE,"Linux kernel","queued","1"), ("b",SCOPE,"Linux DNS","queued","2"),
                ("c",SCOPE,"Linux drivers","cancelled","3"), ("d",FOREIGN,"Linux firewall","queued","4")])
            db.execute("INSERT INTO learning_leases VALUES ('a',?,'leased',1,1100)",(SCOPE,))
            db.execute("INSERT INTO research_candidates VALUES ('cb','b',?)",(SCOPE,))
            db.execute("INSERT INTO research_reviews VALUES ('cb',?,'approved')",(SCOPE,))
        self.snapshot = make_status(str(self.path), SCOPE, self.env, clock=lambda: NOW)
        self.secrets = []
        self.descriptor = issue(TEAM, USER, deliver=self.secrets.append, clock=lambda: NOW)
        self.secret = self.secrets[0]
        self.credential, self.scope = parse_descriptor(self.descriptor, team=TEAM,
            users={USER}, administrators={USER, OTHER}, clock=lambda: NOW)

    def test_status_counts_are_scoped_and_database_unchanged(self):
        before = hashlib.sha256(self.path.read_bytes()).digest()
        expected = {
            "memory status": "1 personal entries",
            "nexus status": "1 stored asserted relationships; 1 evidence attachments",
            "learn status": "1 running",
            "brilliance status": "3 enrolled; 1 historically published",
        }
        for command, snippet in expected.items():
            with self.subTest(command=command):
                result = self.snapshot(action(command))
                self.assertEqual(result.status,"ok")
                self.assertIn(snippet,result.text)
                self.assertNotIn("PRIVATE",result.text)
                self.assertNotIn("OTHER SECRET",result.text)
        self.assertEqual(before,hashlib.sha256(self.path.read_bytes()).digest())
        self.assertIn("1 cancelled",self.snapshot(action("learn status")).text)
        self.assertIn("Evidence retention",self.snapshot(action("brilliance status")).text)

    def test_missing_storage_disabled_and_uninitialized_are_not_zero(self):
        self.env["PHREX_NEXUS_ENABLED"]="0"
        self.assertEqual(self.snapshot(action("nexus status")).status,"unavailable")
        missing = Path(self.tmp.name)/"absent.db"
        result = make_status(str(missing), SCOPE, self.env)(action("memory status"))
        self.assertEqual(result.status,"unavailable")
        self.assertFalse(missing.exists())
        with closing(sqlite3.connect(missing)): pass
        self.assertEqual(make_status(str(missing), SCOPE, self.env)(action("memory status")).status,"unavailable")

    def test_descriptor_requires_explicit_authorized_mapping_and_valid_expiry(self):
        self.assertEqual(self.scope,SCOPE)
        self.assertNotIn(self.secret,json.dumps(self.descriptor))
        self.assertEqual(self.descriptor["digest"],credential_digest(self.secret))
        for team, users, admins, clock in [
            ("T999",{USER},{USER},NOW), (TEAM,{OTHER},{USER},NOW),
            (TEAM,{USER},{OTHER},NOW), (TEAM,{"*"},{"*"},NOW),
            (TEAM,{USER},{USER},NOW+3601), (TEAM,{USER},{USER},NOW-1),
        ]:
            with self.subTest(team=team,users=users,admins=admins,clock=clock):
                with self.assertRaises((ValueError,PermissionError)):
                    parse_descriptor(self.descriptor,team=team,users=users,administrators=admins,clock=lambda: clock)

    def test_separate_capability_and_exact_syntax(self):
        p=Principal(Realm.CLIENT,"runtime-diagnostics","diagnostic")
        dispatch=Dispatcher(Authorization([Grant(p,Capability.RUNTIME_DIAGNOSTICS)]),knowledge_snapshot=self.snapshot)
        for wire in ACTIONS:
            self.assertEqual(dispatch.execute(p,wire).status,"denied")
            self.assertEqual(offline(wire).status,"unavailable")
            self.assertNotIn(wire,COMMANDS)
            self.assertIsNone(resolve(wire))
            self.assertEqual(resolve(wire,knowledge=True)[0].capability,Capability.KNOWLEDGE_STATUS)
        auth=Authorization([Grant(self.credential.principal,Capability.KNOWLEDGE_STATUS)])
        dispatch=Dispatcher(auth,knowledge_snapshot=self.snapshot)
        for denied in ["nexus link A supports B confirm","teach DNS | secret","learn Linux","master Linux confirm",
                       "nexus status U002","memory status T001:U002","knowledge-nexus-status U002",
                       "runtime-health","cloud-verify","status phrexbot"]:
            self.assertNotEqual(dispatch.execute(self.credential.principal,denied).status,"ok")
        self.assertIsNone(action("nexus status\nlearn status"))
        load=Mock(return_value=self.secret)
        request=Mock(return_value=CommandResult("ok","Example","neutral","x"))
        client=KnowledgeClient(28000,load,request)
        self.assertEqual(client("nexus unlink edge confirm").status,"denied")
        load.assert_not_called(); request.assert_not_called()
        self.assertEqual(client("nexus status").status,"ok")
        request.assert_called_once_with("knowledge-nexus-status",28000,self.secret)

    def test_real_loopback_transport_auth_scope_and_expiry(self):
        clock=[NOW]
        with knowledge_transport(credential=self.credential,snapshot=self.snapshot,port=0,clock=lambda:clock[0]) as port:
            client=KnowledgeClient(port,lambda:self.secret,connected)
            self.assertEqual(client("nexus status").status,"ok")
            self.assertIn("1 stored asserted",client("nexus status").text)
            self.assertEqual(connected("knowledge-nexus-status",port,new_credential()).status,"denied")
            self.assertNotEqual(connected("nexus link A supports B confirm",port,self.secret).status,"ok")
            self.assertEqual(connected("runtime-health",port,self.secret).status,"denied")
            self.assertNotEqual(connected("knowledge-nexus-status U002",port,self.secret).status,"ok")
            clock[0]=NOW+3600
            self.assertEqual(client("memory status").status,"denied")
        self.assertEqual(connected("knowledge-memory-status",port,self.secret).status,"unavailable")

    def test_registration_is_opt_in_and_invalid_descriptors_never_bind(self):
        audit=Mock()
        transport=Mock()
        env={**self.env,"PHREX_CONSOLE_KNOWLEDGE_PORT":"28000","PHREX_CONSOLE_KNOWLEDGE_DESCRIPTOR":json.dumps(self.descriptor)}
        with ExitStack() as stack:
            self.assertIsNone(register_knowledge_status(stack,env=env,team=TEAM,users={USER},administrators={USER},audit=audit,transport=transport,clock=lambda:NOW))
            env["PHREX_CONSOLE_KNOWLEDGE_ENABLED"]="true"
            self.assertIsNone(register_knowledge_status(stack,env=env,team=TEAM,users={USER},administrators={OTHER},audit=audit,transport=transport,clock=lambda:NOW))
        transport.assert_not_called()

    def test_valid_registration_binds_only_approved_scope(self):
        audit=Mock()
        env={**self.env,"PHREX_CONSOLE_KNOWLEDGE_ENABLED":"true",
             "PHREX_CONSOLE_KNOWLEDGE_PORT":"28000",
             "PHREX_CONSOLE_KNOWLEDGE_DESCRIPTOR":json.dumps(self.descriptor)}
        recorded=[]
        @contextmanager
        def transport(**kwargs):
            recorded.append(kwargs)
            yield kwargs["port"]
        with ExitStack() as stack:
            port=register_knowledge_status(stack,env=env,team=TEAM,users={USER},
                administrators={USER,OTHER},audit=audit,transport=transport,clock=lambda:NOW)
            self.assertEqual(port,28000)
            self.assertEqual(recorded[0]["credential"],self.credential)
            self.assertIn("1 personal entries",recorded[0]["snapshot"](action("memory status")).text)
        audit.warning.assert_not_called()

    def test_against_actual_neural_storage_schema(self):
        from neural_memory import NeuralMemory
        from nexus_provenance import NexusProvenance
        from research_publication import ResearchPublication
        path=Path(self.tmp.name)/"actual.db"
        memory=NeuralMemory(path)
        NexusProvenance(memory)
        ResearchPublication(memory)
        memory.teach(SCOPE,USER,"Example","private test item")
        memory.teach(FOREIGN,OTHER,"Other","foreign private item")
        snapshot=make_status(str(path),SCOPE,self.env)
        self.assertIn("1 personal entries",snapshot(action("memory status")).text)
        self.assertEqual(snapshot(action("nexus status")).status,"ok")
        self.assertEqual(snapshot(action("learn status")).status,"ok")
        self.assertEqual(snapshot(action("brilliance status")).status,"ok")

    def test_worker_and_cli_explicit_opt_in(self):
        events=Queue()
        request=Mock(return_value=CommandResult("ok","Nexus","operational","count"))
        knowledge_worker("nexus status",request,events)
        self.assertEqual(events.get_nowait()[0],"knowledge_result")
        request.reset_mock()
        knowledge_worker("nexus link foo supports bar confirm",request,events)
        self.assertEqual(events.get_nowait()[1].status,"unavailable")
        request.assert_not_called()
        with self.assertRaises(SystemExit):
            main(["--knowledge-port","28000"])
        with self.assertRaises(SystemExit):
            main(["--neural","--live","--runtime-port","28000","--knowledge-port","28000"])
        with patch("standalone_live.run_live",return_value=0) as run:
            self.assertEqual(main(["--neural","--live","--knowledge-port","28000"]),0)
            self.assertIsInstance(run.call_args.kwargs["knowledge_dispatch"],KnowledgeClient)
        with patch("standalone_live.run_live",return_value=0) as run:
            self.assertEqual(main(["--neural","--live"]),0)
            self.assertNotIn("knowledge_dispatch",run.call_args.kwargs)

if __name__=="__main__":
    unittest.main()
