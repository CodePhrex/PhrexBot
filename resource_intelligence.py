"""Opt-in resource alerts with verified private destination and bounded sampling."""
import math
import os
import re
import threading
import time

RESOURCES = ("CPU", "Memory", "Storage")

class Monitor:
    def __init__(self, warning=85, critical=95, consecutive=3, cooldown=1800):
        if not 0 < warning < critical <= 100 or consecutive < 1 or cooldown < 60:
            raise ValueError("Invalid resource policy")
        self.warning, self.critical = warning, critical
        self.consecutive, self.cooldown = consecutive, cooldown
        self.pending, self.active, self.last = {}, {}, {}

    def observe(self, values, now):
        events = []
        for name in RESOURCES:
            value = values.get(name)
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 100:
                self.pending.pop(name, None)
                continue
            level = "critical" if value >= self.critical else "warning" if value >= self.warning else "normal"
            previous, count = self.pending.get(name, (None, 0))
            count = min(self.consecutive, count + 1) if previous == level else 1
            self.pending[name] = level, count
            active = self.active.get(name, "normal")
            if count < self.consecutive or (level == active and (level == "normal" or now - self.last.get(name, now) < self.cooldown)):
                continue
            events.append((name, level, value))
        return events

    def consume(self, name, level, now):
        self.active[name], self.last[name] = level, now


def verified(client, team, channel):
    if not team or not re.fullmatch(r"[CG][A-Z0-9]{8,}", channel or ""):
        return False
    auth = client.auth_test()
    info = client.conversations_info(channel=channel)["channel"]
    return auth.get("team_id") == team and info.get("id") == channel and all(info.get(k) is v for k, v in (("is_private", True), ("is_member", True), ("is_shared", False), ("is_ext_shared", False), ("is_archived", False)))


def start_resource_monitor(client, team, audit):
    stop = threading.Event()
    channel = os.getenv("PHREX_RESOURCE_ALERT_CHANNEL", "")
    if not channel:
        return stop
    try:
        monitor = Monitor(float(os.getenv("PHREX_RESOURCE_WARNING", "85")), float(os.getenv("PHREX_RESOURCE_CRITICAL", "95")))
    except ValueError:
        audit.warning("Resource monitoring configuration invalid")
        return stop
    def run():
        import psutil
        from runtime_paths import data_root
        while not stop.wait(60):
            try:
                values = {"CPU": psutil.cpu_percent(interval=0.1), "Memory": psutil.virtual_memory().percent, "Storage": psutil.disk_usage(str(data_root())).percent}
                now = time.monotonic()
                for name, level, value in monitor.observe(values, now):
                    if stop.is_set() or not verified(client, team, channel):
                        return
                    # Consume before posting: ambiguous failures must not replay immediately.
                    monitor.consume(name, level, now)
                    from ascii_presentation import connect
                    client.chat_postMessage(**connect(dict(channel=channel, text=f"PHREX | RESOURCE {level.upper()}: {name} {value:.1f}%", mrkdwn=False, unfurl_links=False, unfurl_media=False)))
            except Exception:
                audit.warning("Resource monitoring sample or delivery unavailable")
    threading.Thread(target=run, name="phrex-resource-monitor", daemon=True).start()
    return stop
