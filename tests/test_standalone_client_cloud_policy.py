import unittest
from unittest.mock import MagicMock, patch
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_client_cloud_policy import AUTHORITY, require_client_probe
from standalone_cloud_verification import CloudVerifier
from adaptive_routing import ProviderChain
from cloud_provider import GroqProvider
from gemini_provider import GeminiProvider
from openrouter_provider import OpenRouterProvider
from cerebras_provider import CerebrasProvider


class ClientCloudTests(unittest.TestCase):
    def setUp(self):
        self.principal=Principal(Realm.CLIENT, AUTHORITY, "a"*32)
        self.auth=Authorization([Grant(self.principal, Capability.CLIENT_CLOUD_VERIFY)])

    def adapters(self):
        for name, cls, model in (("Groq", GroqProvider, None),
             ("Gemini", GeminiProvider, "gemini-2.5-flash"),
             ("OpenRouter", OpenRouterProvider, "openai/gpt-oss-20b:free"),
             ("Cerebras", CerebrasProvider, "gpt-oss-120b")):
            session, quota = MagicMock(), MagicMock()
            provider = cls("test-key", session=session, quota=quota) if model is None else cls("test-key", model, quota, session)
            response=session.post.return_value.__enter__.return_value
            response.status_code=200
            response.json.return_value=({"candidates":[{"content":{"parts":[{"text":"private provider reply"}]}}]}
                if name=="Gemini" else {"choices":[{"message":{"content":"private provider reply"}}]})
            yield name, provider, session, quota

    def test_existing_capabilities_cannot_probe(self):
        for capability in Capability:
            if capability is Capability.CLIENT_CLOUD_VERIFY:
                continue
            with self.subTest(capability=capability), self.assertRaises(PermissionError):
                require_client_probe(Authorization([Grant(self.principal, capability)]), self.principal)

    def test_wrong_realms_authorities_and_subjects_even_with_grant(self):
        for principal in (Principal(Realm.SLACK, AUTHORITY, "a"*32),
                          Principal(Realm.CLIENT, "runtime-diagnostics", "a"*32),
                          Principal(Realm.CLIENT, "project", "a"*32),
                          Principal(Realm.CLIENT, AUTHORITY, "admin"),
                          Principal(Realm.CLIENT, AUTHORITY, "b"*32)):
            auth=Authorization([Grant(principal,Capability.CLIENT_CLOUD_VERIFY)]) if principal.subject!="b"*32 else self.auth
            with self.subTest(principal=principal), self.assertRaises(PermissionError):
                require_client_probe(auth, principal)

    @patch("token_usage.record")
    def test_each_provider_fixed_probe_and_observation(self, record):
        for name, provider, session, quota in self.adapters():
            with self.subTest(provider=name):
                verifier=CloudVerifier(provider,clock=iter([1,1.125]).__next__)
                observation=verifier.verify_client(self.auth,self.principal)
                self.assertEqual((observation.state,observation.elapsed_ms,observation.provider),
                                 ("inference verified",125,name))
                self.assertNotIn("private provider reply", repr(observation))
                quota.reserve.assert_called_once_with()
                session.post.assert_called_once()
                body=session.post.call_args.kwargs["json"]
                self.assertFalse(session.post.call_args.kwargs["allow_redirects"])
                if name=="Gemini":
                    self.assertEqual(body["contents"],[{"role":"user","parts":[{"text":"hello"}]}])
                else:
                    self.assertEqual(body["messages"][-1],{"role":"user","content":"hello"})

    def test_provider_entry_denies_before_quota_and_network(self):
        for name, provider, session, quota in self.adapters():
            with self.subTest(provider=name), self.assertRaises(PermissionError):
                provider.verify_client(Authorization(),self.principal)
            quota.reserve.assert_not_called()
            session.post.assert_not_called()

    def test_quota_required_and_exhaustion_prevents_network(self):
        for name, provider, session, quota in self.adapters():
            quota.reserve.side_effect=RuntimeError("quota secret")
            self.assertEqual(CloudVerifier(provider).verify_client(self.auth,self.principal).state,
                             "inference unverified")
            session.post.assert_not_called()
        session=MagicMock()
        provider=GroqProvider("test-key",session=session)
        with self.assertRaises(PermissionError):
            provider.verify_client(self.auth,self.principal)
        session.post.assert_not_called()

    def test_no_chain_fallback_after_failure(self):
        adapters=list(self.adapters())
        _, first, session1, quota1=adapters[0]
        _, second, session2, quota2=adapters[1]
        quota1.reserve.side_effect=RuntimeError("quota exhausted")
        result=CloudVerifier(ProviderChain([("groq",first),("gemini",second)])).verify_client(self.auth,self.principal)
        self.assertEqual((result.state,result.provider),("inference unverified","Groq"))
        session1.post.assert_not_called()
        quota2.reserve.assert_not_called()
        session2.post.assert_not_called()

    def test_no_arbitrary_or_legacy_adapter(self):
        unknown=MagicMock()
        self.assertEqual(CloudVerifier(unknown).verify_client(self.auth,self.principal).state,
                         "inference unverified")
        unknown.verify_client.assert_not_called()
        unknown.answer.assert_not_called()
        with self.assertRaises(PermissionError):
            CloudVerifier(None).verify_client(Authorization(),self.principal)

    @patch("token_usage.record")
    def test_late_result_is_unverified(self, record):
        _, provider, _, _=next(self.adapters())
        result=CloudVerifier(provider,clock=iter([1,47]).__next__).verify_client(self.auth,self.principal)
        self.assertEqual((result.state,result.elapsed_ms),("inference unverified",46000))

    def test_existing_provider_circuit_is_shared(self):
        _, provider, session, quota=next(self.adapters())
        provider.circuit.acquire()
        try:
            self.assertEqual(CloudVerifier(provider).verify_client(self.auth,self.principal).state,
                             "inference unverified")
            quota.reserve.assert_not_called()
            session.post.assert_not_called()
        finally:
            provider.circuit.lock.release()

    def test_probe_has_no_prompt_argument(self):
        _, provider, session, quota=next(self.adapters())
        with self.assertRaises(TypeError):
            provider.verify_client(self.auth,self.principal,"private user prompt")
        quota.reserve.assert_not_called()
        session.post.assert_not_called()
