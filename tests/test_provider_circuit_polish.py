import unittest
from provider_presentation import circuit_provider_payload, provider_payload
from ascii_presentation import _literal, connect
from circuit_presentation import WIDTH

class ProviderCircuitPolishTests(unittest.TestCase):
    def test_live_dashboard_layout(self):
        title="PHREX | Unified Intelligence Dashboard"
        report=title+"\nNeural Lite: enabled; readiness unverified\n\nPrompt screening: local public-input boundary; external screening inactive\n\nVoice transcription and synthesis: adapter foundations only; inactive\n\nModel quotas: local rolling reservation estimates; not provider billing data\n\nPHREX | Provider health\nConfiguration: disabled"
        payload=circuit_provider_payload(report)
        self.assertEqual(payload["text"],report)
        self.assertEqual(payload["response_type"],"ephemeral")
        rendered="\n".join(map(_literal,payload["blocks"]))
        self.assertEqual(rendered.count(title),1)
        self.assertEqual(rendered.count("PHREX | Provider health"),1)
        for row in rendered.splitlines():
            if row.startswith(("+","| ")):
                self.assertEqual(len(row),WIDTH+2)
            else:
                self.assertIn(row.strip(),("|","V"))
        self.assertEqual(connect(payload),payload)
        self.assertIn("external screening",rendered)
        self.assertIn("billing data",rendered)

    def test_unicode_and_denial_preserve_native_payload(self):
        for report in ("Administrator access required.","PHREX | Provider health\nCafé"):
            self.assertEqual(circuit_provider_payload(report),provider_payload(report))

    def test_long_report_budget_and_literal_mentions(self):
        report="PHREX | Provider health\n"+"\n".join(["<!channel> "+"x"*100]*100)
        payload=circuit_provider_payload(report)
        self.assertEqual(payload["text"],report)
        self.assertLessEqual(len(payload["blocks"]),50)
        for block in payload["blocks"]:
            self.assertLessEqual(len(_literal(block)),2800)
        self.assertIn("<!channel>","\n".join(map(_literal,payload["blocks"])))
