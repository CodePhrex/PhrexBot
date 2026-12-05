import logging
import tempfile
import unittest
from pathlib import Path
from audit_categories import categories, project_event
from log_stream import approved

class AuditCategoryTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(categories("command_received"), ("commands",))
        self.assertEqual(categories("workspace_authorization_denied"), ("commands", "security", "errors"))
        self.assertEqual(categories("execution_failed"), ("commands", "intelligence", "performance", "errors"))
        self.assertEqual(categories("slack_response_delivered"), ("commands", "performance"))
        self.assertEqual(categories("queue_rejected"), ("commands", "intelligence", "errors"))

    def test_projection_files_are_local_and_literal(self):
        record = dict(schema=1, timestamp="2026-12-04T22:04:56.941+00:00", event="execution_failed",
                      actor_id="U123", role="administrator", command="status",
                      request_id="abcdef123456", elapsed_ms=1290, arguments={"project":"lab"},
                      raw_prompt="SECRET_DO_NOT_RECORD")
        with tempfile.TemporaryDirectory() as folder:
            try:
                project_event(record, folder)
                self.assertEqual({p.name for p in Path(folder).iterdir()},
                                 {"commands.log", "intelligence.log", "performance.log", "errors.log"})
                for path in Path(folder).iterdir():
                    line = path.read_text(encoding="utf-8").strip()
                    self.assertIn("actor=U123", line)
                    self.assertIn("elapsed=1290ms", line)
                    self.assertNotIn("SECRET_DO_NOT_RECORD", line)
                    self.assertNotIn("\x1b", line)
                    self.assertFalse(approved(line))
                    logger = logging.getLogger("phrex.audit_projection." + path.stem)
                    self.assertFalse(logger.propagate)
                    self.assertEqual(logger.handlers[0].maxBytes, 2*1024*1024)
                    self.assertEqual(logger.handlers[0].backupCount, 3)
            finally:
                for name in ("commands", "security", "intelligence", "performance", "errors"):
                    logger = logging.getLogger("phrex.audit_projection." + name)
                    for handler in list(logger.handlers):
                        logger.removeHandler(handler)
                        handler.close()
