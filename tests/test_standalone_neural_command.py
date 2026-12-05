import unittest
from unittest.mock import patch
from io import StringIO
from standalone_cli import main,neural_command,offline
from standalone_neural_core import CoreUnavailable

class StandaloneNeuralCommandTests(unittest.TestCase):
    def test_explicit_mode_and_prompt_preservation(self):
        with patch("standalone_cli.neural_core.generate",return_value="READY") as generate,patch("sys.stdout",new_callable=StringIO) as output:
            self.assertEqual(main(["--neural","--json","ask","Preserve Case"]),0)
            generate.assert_called_once_with("Preserve Case")
            self.assertIn("READY",output.getvalue())

    def test_no_implicit_inference(self):
        with patch("standalone_cli.neural_core.generate") as generate:
            self.assertNotEqual(offline("ask test").status,"ok")
            self.assertEqual(neural_command("status").status,"denied")
            self.assertEqual(neural_command("help").status,"ok")
            self.assertEqual(neural_command("ask").status,"denied")
            generate.assert_not_called()

    def test_provider_failure_redacted(self):
        with patch("standalone_cli.neural_core.generate",side_effect=CoreUnavailable("sensitive")):
            result=neural_command("ask test")
            self.assertEqual(result.status,"unavailable")
            self.assertNotIn("sensitive",result.text)

    def test_inventory_not_readiness(self):
        with patch("standalone_cli.neural_core.model_available",return_value=True):
            self.assertIn("generation not tested",neural_command("model").text)

    def test_modes_exclusive(self):
        with patch("sys.stderr",new_callable=StringIO):
            with self.assertRaises(SystemExit):
                main(["--neural","--project-session"])
