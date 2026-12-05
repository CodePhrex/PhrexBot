import unittest
from unittest.mock import Mock, patch
from project_reports import project_report

class ProjectReportBoundaryTests(unittest.TestCase):
    def test_read_only_fetch_and_filter(self):
        fetch=Mock(return_value=[])
        repos={"alpha":"CodePhrex/Alpha","beta":"CodePhrex/Beta"}
        out=project_report("status alpha",repos,"test",fetch=fetch,snapshot=Mock(),help_text="guide")
        fetch.assert_called_once_with("CodePhrex/Alpha","pulls?state=open&per_page=1","test")
        self.assertIn("alpha: No open pull requests",out)
        self.assertNotIn("beta:",out)

    def test_invalid_and_help_no_io(self):
        fetch=Mock()
        snapshot=Mock()
        for command in ("help","status missing","status alpha extra","teach DNS"):
            project_report(command,{"alpha":"CodePhrex/Alpha"},"test",fetch=fetch,snapshot=snapshot,help_text="guide")
        fetch.assert_not_called()
        snapshot.assert_not_called()

    def test_snapshot_dependency(self):
        fetch=Mock()
        snapshot=Mock(return_value="snapshot")
        self.assertEqual(project_report("tasks",{},"test",fetch=fetch,snapshot=snapshot,help_text="guide"),"snapshot")
        snapshot.assert_called_once_with()
        fetch.assert_not_called()

    def test_existing_adapter_preserves_report(self):
        import bot
        with patch.object(bot,"github",return_value=[]) as fetch:
            self.assertIn("alpha: No open pull requests",bot.report("status",{"alpha":"CodePhrex/Alpha"},"test"))
            fetch.assert_called_once()
