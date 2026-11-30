import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from timing_history import TimingHistory
from provider_commands import provider_report

class TimingDashboardTests(unittest.TestCase):
    def test_private_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            TimingHistory(root/"inference-timing.db").record(dict(total_duration=2000000000,eval_duration=1000000000,eval_count=4,done_reason="stop",message="SECRET"),True)
            with patch("provider_commands.data_root",return_value=root):
                result = provider_report("providers timing",user="U",team="T",expected_team="T",administrators={"U"})
                self.assertIn("4.0 tokens/s",result)
                self.assertNotIn("SECRET",result)
                self.assertEqual(provider_report("providers timing",user="X",team="T",expected_team="T",administrators={"U"}),"Administrator access required.")
    def test_missing_database(self):
        with TemporaryDirectory() as folder, patch("provider_commands.data_root",return_value=Path(folder)):
            self.assertIn("No timing observations",provider_report("providers timing",user="U",team="T",expected_team="T",administrators={"U"}))
