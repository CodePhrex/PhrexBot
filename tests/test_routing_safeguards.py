import unittest
from unittest.mock import patch
from adaptive_routing import configured_cloud
from cloud_provider import ProviderCircuit

class RoutingSafeguardsTests(unittest.TestCase):
    @patch.dict("os.environ", {"PHREX_CLOUD_ENABLED":"true", "PHREX_CLOUD_PROVIDER":"ollama", "PHREX_CLOUD_MODEL":"example:cloud"}, clear=True)
    def test_legacy_disabled(self):
        self.assertIsNone(configured_cloud())
    def test_circuit_states(self):
        circuit = ProviderCircuit(clock=lambda: 10)
        self.assertIn("eligible", circuit.status())
        circuit.acquire()
        self.assertEqual(circuit.status(), "busy")
        circuit.failure(429, "60")
        circuit.lock.release()
        self.assertEqual(circuit.status(), "cooling down")
        circuit.failure(401)
        self.assertEqual(circuit.status(), "suspended")
