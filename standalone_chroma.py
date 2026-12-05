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
    return datetime.now().astimezone().isoformat(timespec="seconds")

def turn_header(role, text, color=False):
    return role_line(role, f"[{local_timestamp()}] {text}", color)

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
