import unittest
from groq_registry import MODELS, DEFAULT_CHAT, require_model

class GroqRegistryTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(MODELS),9)
        self.assertEqual(require_model(DEFAULT_CHAT,"chat"),DEFAULT_CHAT)
        for model, capability in MODELS.items():
            self.assertEqual(require_model(model,capability),model)
            if capability != "chat":
                with self.assertRaises(ValueError): require_model(model,"chat")
    def test_unknown_and_invalid(self):
        for model in ("unknown",None,[],"allam-2-7b"):
            with self.assertRaises(ValueError): require_model(model,"chat")
        with self.assertRaises(ValueError): require_model("unknown",None)
