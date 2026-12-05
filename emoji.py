from brand import EMOJI

COMMAND_EMOJI = {'status': 'ai', 'builds': 'build', 'progress': 'build', 'digest': 'ai', 'alerts': 'ai', 'approvals': 'approval', 'security': 'secure', 'tasks': 'ai', 'help': 'ai'}

def command_emoji(command):
    parts = command.lower().split()
    return EMOJI[COMMAND_EMOJI.get(parts[0] if parts else 'help', 'ai')]

# Status indicators describe PR presence, never overall health.
from types import MappingProxyType
STATUS_ICONS = MappingProxyType({"projects":"📦","open":"🔀","clear":"✅","unknown":"❔","repository":"📁","pulls":"🔀","workflows":"🧪"})

def status_icon(state):
    return STATUS_ICONS[{"Open pull requests present":"open","No open pull requests":"clear"}.get(state,"unknown")]
