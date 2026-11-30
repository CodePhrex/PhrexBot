import unittest
from provider_presentation import provider_payload

class ProviderPresentationTests(unittest.TestCase):
    def test_dashboard(self):
        report = "PHREX | Unified Intelligence Dashboard\nNeural Lite: enabled\n\nPHREX | Provider health\n<!channel>"
        payload = provider_payload(report)
        self.assertEqual(payload["text"], report)
        self.assertEqual(payload["response_type"], "ephemeral")
        self.assertEqual([b["type"] for b in payload["blocks"]], ["header","section","divider","header","section","context"])
        self.assertEqual(payload["blocks"][4]["text"], {"type":"plain_text","text":"<!channel>"})

    def test_denial(self):
        self.assertEqual(provider_payload("Administrator access required."), {"text":"Administrator access required.","response_type":"ephemeral"})

    def test_bounds(self):
        report = "\n".join("PHREX | Header" for _ in range(50))
        self.assertNotIn("blocks", provider_payload(report))
        self.assertNotIn("blocks", provider_payload("PHREX | " + "x"*12000))
