import unittest
from types import SimpleNamespace
from queue import Queue
from threading import Event
from standalone_live import History, window_rows, inference_worker
from standalone_cli import main

class LiveTests(unittest.TestCase):
    def test_refresh(self):
        h=History()
        m=h.add("YOU","Hello")
        self.assertIn("Now",h.rows(80,m.born)[0][1])
        self.assertIn("A few seconds ago",h.rows(80,m.born+5)[0][1])
        self.assertIn("2 minutes ago",h.rows(80,m.born+120)[0][1])
    def test_float_boundary(self):
        from standalone_chroma import relative_timestamp
        self.assertEqual(relative_timestamp(119.999999999), "2 minutes ago")
        self.assertEqual(relative_timestamp(119.9), "1 minute ago")
    def test_history_and_clear(self):
        h=History()
        for i in range(110): h.add("YOU",str(i))
        self.assertEqual(len(h.messages),100)
        h.scroll=100000
        self.assertTrue(window_rows(h,80,20,0))
        h.requests.append("hello")
        h.context.remember("hello","world")
        h.clear()
        self.assertFalse(h.messages)
        self.assertFalse(h.requests)
        self.assertEqual(len(h.context.messages("new")),1)
    def test_stream(self):
        core=SimpleNamespace(stream_generate=lambda *a,**k:(x for x in ("one"," two")))
        events=Queue()
        inference_worker("test",History().context,SimpleNamespace(tokens=32,keep_alive="0"),core,events,Event())
        self.assertEqual(events.get()[0],"chunk")
        self.assertEqual(events.get()[0],"chunk")
        self.assertEqual(events.get()[1][0],"one two")
        self.assertEqual(events.get()[0],"finished")
    def test_control_literal(self):
        h=History()
        self.assertNotIn("\x1b",h.add("PHREX","\x1b[2J").text)
    def test_mode_boundary(self):
        for args in (["--live"],["--neural","--live","ask","hello"],["--neural","--live","--json"]):
            with self.assertRaises(SystemExit): main(args)
