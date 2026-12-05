import json
import unittest
from threading import Event
from unittest.mock import patch
from standalone_telemetry import Heartbeat,InferenceStats,banner
from standalone_neural_core import MODEL,DIGEST,stream_generate,CoreUnavailable

class TelemetryTests(unittest.TestCase):
    def test_stats(self):
        s=InferenceStats()
        s.capture({"eval_count":16,"eval_duration":2000000000})
        self.assertEqual(s.summary(),"16 generated tokens · 8.0 tokens/s (provider)")
        s.capture({"eval_count":True,"eval_duration":0})
        self.assertEqual(s.summary(),"")

    def test_heartbeat_stops(self):
        tick=Event()
        seen=[]
        def write(message):
            seen.append(message)
            tick.set()
        h=Heartbeat(write,interval=.01)
        h.start()
        try:
            self.assertTrue(tick.wait(1))
        finally:
            h.close()
        self.assertIsNone(h._thread)
        self.assertIn("Awaiting first response",seen[0])

    def test_final_frame_metrics(self):
        with patch("standalone_neural_core.requests.Session") as factory:
            r=factory.return_value.__enter__.return_value.request.return_value.__enter__.return_value
            r.status_code=200
            tags=json.dumps({"models":[{"name":MODEL,"digest":DIGEST}]}).encode()
            frame=json.dumps({"model":MODEL,"done":True,"response":"OK","eval_count":2,"eval_duration":500000000}).encode()+b"\n"
            r.iter_content.side_effect=[[tags],[frame]]
            stats=InferenceStats()
            self.assertEqual(list(stream_generate("test",stats=stats)),["OK"])
            self.assertEqual(stats.generated_tokens,2)
            self.assertIn("4.0 tokens/s",stats.summary())

    def test_banner_truthful(self):
        self.assertIn("Readiness: untested",banner(MODEL,128,"2m"))
