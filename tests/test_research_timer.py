import unittest
from unittest.mock import Mock,patch
from research_timer import ResearchTimer

class TimerTests(unittest.TestCase):
    @patch("research_timer.threading.Thread")
    def test_disabled_and_invalid(self,thread):
        log=Mock()
        ResearchTimer({},log).start()
        ResearchTimer({"PHREX_RESEARCH_EXECUTION_ENABLED":"1","PHREX_RESEARCH_INTERVAL_SECONDS":"0"},log).start()
        thread.assert_not_called()
        log.warning.assert_called_once_with("Research configuration rejected")

    @patch("research_timer.tick")
    def test_one_cycle_and_metadata_only(self,tick):
        log=Mock()
        timer=ResearchTimer({"PHREX_RESEARCH_EXECUTION_ENABLED":"1","SLACK_BOT_TOKEN":"secret"},log)
        def cycle(config):
            self.assertNotIn("SLACK_BOT_TOKEN",config)
            timer.set()
            return {"status":"quarantined","subject":"private"}
        tick.side_effect=cycle
        timer.start()
        self.assertTrue(timer.join())
        tick.assert_called_once()
        self.assertEqual([c.args[0] for c in log.info.call_args_list],
            ["Research scheduler started","Research candidate ready for review","Research scheduler stopped"])
        with self.assertRaises(RuntimeError):
            timer.start()
