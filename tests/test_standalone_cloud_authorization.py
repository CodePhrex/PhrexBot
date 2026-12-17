import unittest
from unittest.mock import Mock
from standalone_identity import Authorization, Capability, Grant, Principal, Realm
from standalone_cloud_authorization import verify_cloud

class CloudAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.principal=Principal(Realm.SLACK,"team","admin")
        self.verifier=Mock()
        self.policy=dict(expected_team="team",administrators={"admin"})

    def invoke(self, capability, principal=None, **policy):
        auth=Authorization([Grant(self.principal,capability)])
        return verify_cloud(self.verifier,auth,principal or self.principal,**dict(self.policy,**policy))

    def test_explicit_cloud_grant(self):
        self.invoke(Capability.CLOUD_VERIFY)
        self.verifier.verify.assert_called_once_with(user_id="admin",team_id="team",**self.policy)

    def test_existing_grants_do_not_authorize(self):
        for cap in (Capability.CATALOG,Capability.PROJECT,Capability.RUNTIME_DIAGNOSTICS):
            with self.assertRaises(PermissionError):
                self.invoke(cap)
        self.verifier.verify.assert_not_called()

    def test_no_client_identity_linking(self):
        with self.assertRaises(PermissionError):
            self.invoke(Capability.CLOUD_VERIFY,Principal(Realm.CLIENT,"team","admin"))
        self.verifier.verify.assert_not_called()

    def test_wrong_team_or_removed_admin(self):
        for policy in (dict(expected_team="other"),dict(administrators=set())):
            with self.assertRaises(PermissionError):
                self.invoke(Capability.CLOUD_VERIFY,**policy)
        self.verifier.verify.assert_not_called()
