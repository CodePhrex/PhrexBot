import json
import unittest
from gateway_protocol import (CommandRequest,decode_request,encode_request,
    encode_response,decode_response,MAX_REQUEST_BYTES,MAX_RESPONSE_BYTES)
from standalone_commands import CommandResult

class GatewayProtocolTests(unittest.TestCase):
    ID="a"*32

    def request(self,**extra):
        return json.dumps(dict(version=1,request_id=self.ID,command="help",**extra)).encode()

    def test_round_trip(self):
        request=CommandRequest(self.ID,"status alpha")
        self.assertEqual(decode_request(encode_request(request)),request)
        result=CommandResult("ok","PHREX","operational","Repository snapshot\n✅")
        self.assertEqual(decode_response(encode_response(self.ID,result),self.ID),result)

    def test_caller_cannot_supply_identity_or_policy(self):
        for key,value in (("principal","admin"),("token","secret"),("connected",True),("repos",{}),("capability","project.read")):
            with self.assertRaises(ValueError):
                decode_request(self.request(**{key:value}))

    def test_malformed_requests(self):
        for raw in (b"",b"x"* (MAX_REQUEST_BYTES+1),b"\xff",b"[]",b"null",
                    b'{"version":1,"version":1}',b'{"version":NaN}',
                    b'['*2000+b']'*2000):
            with self.assertRaises(ValueError):
                decode_request(raw)
        for values in ({"version":True},{"version":2},{"command":"help\n"},{"command":"x"*257},
                       {"command":"\ud800"},{"command":None},{"request_id":"*"}):
            data={"version":1,"request_id":self.ID,"command":"help"}
            data.update(values)
            with self.assertRaises(ValueError):
                decode_request(json.dumps(data).encode())

    def test_response_binding_and_validation(self):
        result=CommandResult("ok","PHREX","neutral","hello")
        raw=encode_response(self.ID,result)
        with self.assertRaises(ValueError):
            decode_response(raw,"b"*32)
        with self.assertRaises(ValueError):
            decode_response(b"x"*(MAX_RESPONSE_BYTES+1),self.ID)
        for result in (CommandResult("unknown","PHREX","neutral","hello"),
                       CommandResult("ok","PHREX","unknown","hello"),
                       CommandResult("ok","PHREX","neutral","x"*24001),
                       CommandResult("ok","PHREX","neutral","\x00"),
                       CommandResult("ok","","neutral","hello")):
            with self.assertRaises(ValueError):
                encode_response(self.ID,result)

    def test_response_rejects_extra_fields_and_bad_types(self):
        data=json.loads(encode_response(self.ID,CommandResult("ok","PHREX","neutral","hello")))
        for key,value in (("status",[]),("tone",{}),("principal","admin"),("version",True)):
            candidate=dict(data)
            candidate[key]=value
            with self.assertRaises(ValueError):
                decode_response(json.dumps(candidate).encode(),self.ID)
