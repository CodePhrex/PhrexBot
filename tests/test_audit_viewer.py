import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from audit_viewer import parse, render, matches, read_batch

class AuditViewerTests(unittest.TestCase):
    def record(self):
        return {"schema":1,"timestamp":"2026-12-04T22:04:56.941+00:00",
                "event":"command_received","actor_id":"U123","role":"administrator",
                "command":"status","request_id":"abcdef123456","elapsed_ms":0,
                "arguments":{"project":"lab"}}
    def test_color_and_emoji_optional(self):
        row=self.record()
        plain=render(row,utc=True)
        self.assertIn("2026-12-04T22:04:56.941+00:00",plain)
        self.assertIn("actor=U123",plain)
        self.assertIn("project=lab",plain)
        self.assertNotIn("\x1b",plain)
        self.assertIn("\x1b[36m",render(row,color=True))
        self.assertIn("🔵",render(row,emoji=True))
    def test_control_characters_neutralized(self):
        row=self.record()
        row["actor_id"]="U123\x1b[31m\n"
        self.assertNotIn("\x1b",render(row))
        self.assertNotIn("\n",render(row))
    def test_invalid_records(self):
        for line in ("invalid","[]",'{"schema":1,"event":"x","timestamp":"2026-12-04"}'):
            self.assertIsNone(parse(line))
    def test_filters(self):
        args=Namespace(actor="U123",command="status",event=None,request=None)
        self.assertTrue(matches(self.record(),args))
        args.actor="U999"
        self.assertFalse(matches(self.record(),args))
    def test_partial_record_not_consumed(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"audit.jsonl"
            line=json.dumps(self.record()).encode()
            p.write_bytes(line+b"\n"+line)
            identity,offset,rows=read_batch(p,tail=10)
            self.assertEqual(len(rows),1)
            self.assertEqual(offset,len(line)+1)
            with p.open("ab") as f:
                f.write(b"\n")
            _,_,rows=read_batch(p,offset)
            self.assertEqual(len(rows),1)
