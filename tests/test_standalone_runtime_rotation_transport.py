import unittest
from gateway_auth import new_credential,credential_digest
from standalone_runtime_credentials import issue,parse_descriptor
from standalone_runtime_transport import diagnostic_transport
from standalone_cli import connected

class RotationTransportTests(unittest.TestCase):
    def test_live_rotation_without_restart(self):
        now=[1000]
        clock=lambda:now[0]
        secrets=[]
        original=issue(deliver=secrets.append,clock=clock,lifetime=600)
        handles=[]
        snapshot=lambda:dict(runtime="responsive",local_model="available",cloud="unknown",sentinel="unknown")
        with diagnostic_transport(credential=parse_descriptor(original,clock=clock),
                                  snapshot=snapshot,clock=clock,host_rotation=handles.append) as port:
            self.assertEqual(connected("runtime-health",port,secrets[0]).status,"ok")
            now[0]=1600
            self.assertEqual(connected("runtime-health",port,secrets[0]).status,"denied")
            fresh=new_credential()
            handles[0].replace(dict(original,digest=credential_digest(fresh),expires_at=5200))
            self.assertEqual(connected("runtime-health",port,fresh).status,"ok")
            self.assertEqual(connected("runtime-health",port,secrets[0]).status,"denied")
            self.assertEqual(connected("status",port,fresh).status,"denied")
        self.assertEqual(handles[0].remaining(),0)
        self.assertIsNone(handles[0].registry.authenticate("Bearer "+fresh))
