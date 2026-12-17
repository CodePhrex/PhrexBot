"""Semantic terminal roles; labels remain meaningful without ANSI."""
from types import MappingProxyType
from datetime import datetime

ROLE_COLORS = MappingProxyType({
    "YOU": "95", "PHREX": "96", "PROCESSING": "93",
    "NEURAL CLOUD": "94", "SENTINEL": "92", "SUCCESS": "92",
    "WARNING": "33", "ERROR": "91", "SYSTEM": "37", "TELEMETRY": "90",
})

def _paint(text, role, color):
    code = ROLE_COLORS[role]
    return f"\x1b[{code}m{text}\x1b[0m" if color else text

def role_prefix(role, color=False):
    return _paint("\u2502", role, color)

def role_line(role, text, color=False):
    return f"{role_prefix(role,color)} {_paint(role,role,color)} | {text}"

def local_timestamp():
    """Human-facing local clock; audit timestamps use their own format."""
    now = datetime.now().astimezone()
    return clock_label(now)

def clock_label(value):
    local = value.astimezone()
    return f"{local.hour % 12 or 12}:{local.minute:02d} {'AM' if local.hour < 12 else 'PM'}"

def relative_timestamp(seconds):
    """Elapsed monotonic duration, evaluated when the label is printed."""
    seconds = max(0, int(seconds + 0.000001))
    if seconds < 3:
        return "Now"
    if seconds < 10:
        return "A few seconds ago"
    if seconds < 60:
        return f"{seconds} seconds ago"
    minutes = seconds // 60
    if minutes < 60:
        return "1 minute ago" if minutes == 1 else f"{minutes} minutes ago"
    hours = minutes // 60
    if hours < 24:
        return "1 hour ago" if hours == 1 else f"{hours} hours ago"
    days = hours // 24
    return "Yesterday" if days == 1 else f"{days} days ago"

def turn_header(role, text, color=False, *, elapsed=None):
    stamp = local_timestamp()
    if elapsed is not None:
        stamp += " | " + relative_timestamp(elapsed)
    return role_line(role, f"[{stamp}] {text}", color)

def user_prompt(color=False):
    return "\n"+_paint("YOU >","YOU",color)+f" [{local_timestamp()}] "


class ProcessingDisplay:
    """One transient line on ANSI terminals; persistent lines otherwise."""
    def __init__(self, write, color=False):
        self.write = write
        self.color = color
        self.active = False

    def update(self, message):
        line = role_line("PROCESSING", message, self.color)
        if self.color:
            self.write("\r\x1b[2K"+line)
            self.active = True
        else:
            self.write(line+"\n")

    def close(self):
        if self.active:
            self.write("\r\x1b[2K")
            self.active = False

class ResponseStream:
    """Preserve fragments immediately; identify fenced code across chunk boundaries."""
    def __init__(self, write, color=False):
        self.write = write
        self.color = color
        self.at_start = True
        self.in_code = False
        self.probe = ""
        self.fence = False
        self.marker = chr(96)*3
        self.pending = []
        self.pending_style = None

    def _flush(self):
        if self.pending:
            text = "".join(self.pending)
            self.write(_paint(text,"PHREX",self.color) if self.pending_style else text)
            self.pending.clear()

    def _emit(self, text):
        if text:
            style = self.color and (self.in_code or self.fence)
            if style != self.pending_style:
                self._flush()
                self.pending_style = style
            self.pending.append(text)

    def feed(self, text):
        for ch in text:
            if self.at_start:
                self._flush()
                self.write(role_prefix("PHREX",self.color)+" ")
                self.at_start = False
            if ch == "\n":
                self._emit(self.probe)
                self.probe = ""
                self._flush()
                self.write(ch)
                self.at_start = True
                self.fence = False
                continue
            if self.fence:
                self._emit(ch)
            elif self.probe is not None:
                self.probe += ch
                if self.probe == self.marker:
                    self.in_code = not self.in_code
                    self.fence = True
                    self._emit(self.probe)
                    self.probe = None
                elif not self.marker.startswith(self.probe):
                    self._emit(self.probe)
                    self.probe = None
            else:
                self._emit(ch)

        self._flush()

    def close(self):
        self._emit(self.probe)
        self.probe = None
        self._flush()

def result_role(status, tone):
    """Classify trusted result metadata, never model-generated prose."""
    if tone == "critical" or status == "denied":
        return "ERROR"
    if status != "ok" or tone == "warning":
        return "WARNING"
    return "SYSTEM"
