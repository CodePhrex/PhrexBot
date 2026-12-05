"""Local-only numeric resource telemetry, independent of Slack delivery."""
from datetime import datetime, timezone
from threading import Event, Thread
from time import monotonic
import math
from uuid import uuid4
from resource_intelligence import Monitor
from runtime_paths import data_root
from command_audit import write_event

def sample(metrics, folder):
    values = {}
    probes = {"cpu_percent": lambda: metrics.cpu_percent(interval=0.1),
              "memory_percent": lambda: metrics.virtual_memory().percent,
              "storage_percent": lambda: metrics.disk_usage(str(folder)).percent}
    for key, probe in probes.items():
        try:
            value = probe()
            if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100:
                values[key] = round(value, 1)
        except Exception:
            continue
    return values

class ResourceAudit:
    def __init__(self, sink=write_event):
        self.sink = sink
        self.started = monotonic()
        self.reference = uuid4().hex[:12]
        self.monitor = Monitor()
        self.unavailable = False

    def emit(self, event, **fields):
        self.sink(dict(schema=1, source="system", actor_id=None, workspace_id=None,
                       role="system", command="resource_monitor", arguments={},
                       request_id=self.reference, event=event,
                       timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                       elapsed_ms=int((monotonic()-self.started)*1000), **fields))

    def observe(self, values, now):
        bounded = {key: round(value, 1) for key, value in values.items()
                   if key in ("cpu_percent", "memory_percent", "storage_percent")
                   and type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100}
        incomplete = len(bounded) != 3
        if incomplete != self.unavailable:
            self.emit("resource_sample_failed" if incomplete else "resource_sampling_recovered")
            self.unavailable = incomplete
        if bounded:
            self.emit("resource_sample", **bounded)
        readings = {name: bounded.get(key) for name, key in
                    (("CPU", "cpu_percent"), ("Memory", "memory_percent"), ("Storage", "storage_percent"))}
        for name, level, value in self.monitor.observe(readings, now):
            self.monitor.consume(name, level, now)
            self.emit("resource_recovered" if level == "normal" else "resource_" + level,
                      resource=name, utilization_percent=value)

def start_resource_audit(audit):
    stop = Event()
    def run():
        try:
            import psutil
            monitor = ResourceAudit()
            monitor.emit("resource_monitor_started")
            while not stop.is_set():
                monitor.observe(sample(psutil, data_root()), monotonic())
                if stop.wait(60):
                    break
        except Exception:
            audit.warning("Resource audit unavailable")
    Thread(target=run, name="phrex-resource-audit", daemon=True).start()
    return stop
