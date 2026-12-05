"""Semantic terminal roles; labels remain meaningful without ANSI."""
from types import MappingProxyType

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

def user_prompt(color=False):
    return "\n"+_paint("YOU >","YOU",color)+" "
