import json
import unittest
from unittest.mock import patch
import requests
from standalone_neural_core import MODEL,DIGEST,BASE,MAX_BYTES,CoreUnavailable,model_available,generate

class StandaloneNeuralCoreTests(unittest.TestCase):
    def provider(self,session,inventory=None,result=None):
        tags={"models":[{"name":MODEL,"digest":DIGEST}]}
        answer={"model":MODEL,"done":True,"response":"Local answer"}
        def request(method,url,**kwargs):
            from unittest.mock import MagicMock
            cm=MagicMock()
            response=cm.__enter__.return_value
            response.status_code=200
            response.iter_content.return_value=[json.dumps((tags if inventory is None else inventory) if method=="GET" else (answer if result is None else result)).encode()]
            return cm
        session.request.side_effect=request

    def test_verified_model_and_generation(self):
        with patch("standalone_neural_core.requests.Session") as factory:
            session=factory.return_value.__enter__.return_value
            self.provider(session)
            self.assertTrue(model_available())
            self.assertEqual(generate("Explain DNS"),"Local answer")
            self.assertFalse(session.trust_env)
            args,kwargs=session.request.call_args
            self.assertEqual(args,("POST",BASE+"/api/generate"))
            self.assertFalse(kwargs["allow_redirects"])
            self.assertEqual(kwargs["json"]["model"],MODEL)
            self.assertFalse(kwargs["json"]["stream"])
            self.assertEqual(kwargs["json"]["options"]["num_predict"],256)

    def test_bad_model_never_generates(self):
        for models in ([],[{"name":MODEL,"digest":"wrong"}],[{"name":MODEL,"digest":DIGEST,"remote_host":"cloud"}]):
            with patch("standalone_neural_core.requests.Session") as factory:
                session=factory.return_value.__enter__.return_value
                self.provider(session,inventory={"models":models})
                with self.assertRaises(CoreUnavailable):
                    generate("test")
                self.assertEqual(session.request.call_count,1)

    def test_invalid_prompt_no_io(self):
        with patch("standalone_neural_core.requests.Session") as factory:
            for prompt in ("","x"*2001,"bad\n","bad\x00",None):
                with self.assertRaises(ValueError):
                    generate(prompt)
            factory.assert_not_called()

    def test_invalid_result_and_transport(self):
        with patch("standalone_neural_core.requests.Session") as factory:
            session=factory.return_value.__enter__.return_value
            self.provider(session,result={"model":MODEL,"done":False,"response":"partial"})
            with self.assertRaises(CoreUnavailable):
                generate("test")
            session.request.side_effect=requests.Timeout("sensitive details")
            with self.assertRaisesRegex(CoreUnavailable,"Local provider request failed"):
                generate("test")
            self.assertFalse(model_available())

    def test_response_budget_and_redirect(self):
        with patch("standalone_neural_core.requests.Session") as factory:
            response=factory.return_value.__enter__.return_value.request.return_value.__enter__.return_value
            response.status_code=302
            self.assertFalse(model_available())
            response.status_code=200
            response.iter_content.return_value=[b"x"*(MAX_BYTES+1)]
            self.assertFalse(model_available())
