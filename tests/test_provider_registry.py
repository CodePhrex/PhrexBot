import os
import unittest
from pathlib import Path
from unittest.mock import patch
from adaptive_routing import cloud_configuration, PROVIDERS

class RegistryTests(unittest.TestCase):
    def test_configuration(self):
        for provider, (name, cls, model) in PROVIDERS.items():
            with self.subTest(provider=provider):
                prefix = "PHREX_" + provider.upper() + "_"
                env = {"PHREX_CLOUD_ENABLED":"true", "PHREX_CLOUD_PROVIDER":provider, prefix+"API_KEY":"test", prefix+"FREE_TIER_CONFIRMED":"true", prefix+"MODEL":model, prefix+"DAILY_REQUESTS":"10", prefix+"DAILY_RESERVED_TOKENS":"5120"}
                with patch.dict(os.environ, env, clear=True), patch("runtime_paths.data_root", return_value=Path.cwd()):
                    self.assertIsInstance(cloud_configuration()[1], cls)
                    for key in (prefix+"FREE_TIER_CONFIRMED", prefix+"MODEL", prefix+"DAILY_REQUESTS"):
                        with patch.dict(os.environ, {key:""}):
                            self.assertIsNone(cloud_configuration()[1])
                    with patch.dict(os.environ, {"PHREX_CLOUD_ENABLED":"false"}):
                        self.assertIsNone(cloud_configuration()[1])
