import unittest
from unittest.mock import Mock
from standalone_cloud_verification import CloudVerifier, PROBE_PROMPT

class CloudVerificationTests(unittest.TestCase):
    def setUp(self):
        self.cloud=Mock()
        self.cloud.answer.return_value="Hello!"
        self.identity=dict(user_id="admin",team_id="team",expected_team="team",administrators={"admin"})

    def test_verified_cloud_only(self):
        result=CloudVerifier(self.cloud).verify(**self.identity)
        self.assertEqual(result.state,"inference verified")
        self.cloud.answer.assert_called_once_with(PROBE_PROMPT,public_approved=True,**self.identity)
        self.assertNotIn("Hello!",repr(result))

    def test_no_fabricated_authority(self):
        with self.assertRaises(PermissionError):
            CloudVerifier(self.cloud).verify(**dict(self.identity,user_id="*"))
        self.cloud.answer.assert_not_called()

    def test_disabled(self):
        self.assertEqual(CloudVerifier(None).verify(**self.identity).state,"not configured")

    def test_failure_sanitized(self):
        self.cloud.answer.side_effect=RuntimeError("private details")
        result=CloudVerifier(self.cloud).verify(**self.identity)
        self.assertEqual(result.state,"inference unverified")
        self.assertNotIn("private",repr(result))

    def test_empty_response_not_verified(self):
        self.cloud.answer.return_value=" "
        self.assertEqual(CloudVerifier(self.cloud).verify(**self.identity).state,"inference unverified")

    def test_single_flight(self):
        verifier=CloudVerifier(self.cloud)
        verifier._lock.acquire()
        try:
            self.assertEqual(verifier.verify(**self.identity).state,"busy")
            self.cloud.answer.assert_not_called()
        finally:
            verifier._lock.release()
