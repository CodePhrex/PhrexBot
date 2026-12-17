import unittest
from queue import Queue
from unittest.mock import Mock,patch
from standalone_live import project_worker
from standalone_commands import CommandResult
from standalone_cli import main

class ProjectLiveTests(unittest.TestCase):
    def test_only_read_commands(self):
        for command in ("providers benchmark","repair","status a b","ask status"):
            events=Queue()
            dispatch=Mock()
            project_worker(command,dispatch,events)
            dispatch.assert_not_called()
            self.assertEqual(events.get()[0],"project_error")
            self.assertEqual(events.get()[0],"project_finished")
    def test_report(self):
        events=Queue()
        result=CommandResult("ok","Report","operational","Data")
        dispatch=Mock(return_value=result)
        project_worker("status phrexbot",dispatch,events)
        dispatch.assert_called_once_with("status phrexbot")
        self.assertEqual(events.get(),("project_result",result))
        self.assertEqual(events.get()[0],"project_finished")
    def test_opt_in(self):
        for args in (["--live-projects"],["--neural","--live-projects"],["--neural","--live","--live-projects"]):
            with self.assertRaises(SystemExit): main(args)
    def test_no_implicit_credentials(self):
        with patch("standalone_cli.sys.stdin.isatty",return_value=False):
            with self.assertRaises(SystemExit):
                main(["--neural","--live","--live-projects","--project","phrexbot"])
