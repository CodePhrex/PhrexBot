import unittest
from dataclasses import FrozenInstanceError
from ci_sentinel_regression_profile import RegressionProfile, select_profile, PRODUCTION_PROFILES

class ProfileTests(unittest.TestCase):
    def profile(self, **overrides):
        fields=dict(repository="CodePhrex/PhrexBot",identifier="python-v1",
                    image_digest="a"*64,harness_digest="b"*64)
        fields.update(overrides)
        return RegressionProfile(**fields)

    def test_exact_profile(self):
        profile=self.profile()
        self.assertIs(select_profile(profile.repository,profile.identifier,{profile.repository:profile}),profile)

    def test_cross_repository_rejected(self):
        profile=self.profile()
        self.assertIsNone(select_profile("CodePhrex/PhrexDNA",profile.identifier,{"CodePhrex/PhrexDNA":profile}))

    def test_wrong_identifier(self):
        profile=self.profile()
        self.assertIsNone(select_profile(profile.repository,"other",{profile.repository:profile}))

    def test_untrusted_mapping_rejected(self):
        self.assertIsNone(select_profile("CodePhrex/PhrexBot","python-v1",{"CodePhrex/PhrexBot":{"identifier":"python-v1"}}))

    def test_invalid_configuration(self):
        for overrides in (dict(repository="Other/Repo"),dict(identifier="../test"),
                          dict(image_digest="latest"),dict(harness_digest="invalid"),
                          dict(timeout_seconds=181),dict(memory_mib=2049),
                          dict(cpu_count=3),dict(pids_limit=257),dict(cpu_count=True)):
            with self.subTest(overrides=overrides),self.assertRaises(ValueError):
                self.profile(**overrides)

    def test_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            self.profile().cpu_count=2

    def test_production_default_disabled(self):
        self.assertEqual(PRODUCTION_PROFILES,{})
