import unittest
import threading
from time import time
from unittest.mock import patch
from standalone_cli import offline,connected,render,main
from standalone_commands import CommandResult
from gateway_auth import Credential,CredentialRegistry,new_credential,credential_digest
from gateway_http import create_server
from standalone_identity import Principal,Realm,Grant,Capability,Authorization
from standalone_dispatch import Dispatcher

class StandaloneCLITests(unittest.TestCase):
    def test_offline_no_network(self):
        with patch("standalone_cli.http.client.HTTPConnection",side_effect=AssertionError):
            self.assertEqual(offline("help").status,"ok")
            self.assertEqual(offline("status").status,"denied")

    def test_render_controls(self):
        result=CommandResult("ok","PHREX","neutral","hello\x1b[31m\x85\u202e")
        self.assertNotIn("\x1b",render(result))
        self.assertNotIn("\u202e",render(result))
        self.assertIn("\x1b[37m",render(result,color=True))
        self.assertIn('"status": "ok"',render(result,json_output=True))

    def test_live_gateway(self):
        secret=new_credential()
        p=Principal(Realm.CLIENT,"gateway","cli")
        registry=CredentialRegistry([Credential(credential_digest(secret),p,int(time())+60)])
        server=create_server(registry,Dispatcher(Authorization([Grant(p,Capability.CATALOG)])))
        thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.02},daemon=True)
        thread.start()
        try:
            self.assertEqual(connected("help",server.server_port,secret).status,"ok")
            self.assertEqual(connected("help",server.server_port,new_credential()).status,"denied")
            self.assertEqual(connected("status",server.server_port,secret).status,"denied")
        finally:
            server.shutdown()
            thread.join(5)
            server.server_close()
